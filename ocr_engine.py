"""Mesin OCR: mengubah PDF/gambar hasil scan menjadi PDF searchable.

Memakai Tesseract yang sudah tertanam di PyMuPDF, jadi hanya butuh folder
`tessdata` berisi file *.traineddata — tidak perlu install Tesseract.
"""
import os
import re
import sys

import pymupdf

from pdf_common import (  # noqa: F401  (diekspor ulang untuk GUI & tes)
    TEMP_PREFIX, InvalidInputError, MissingFileError, OperationCancelled,
    UserError, atomic_save, check_input_exists, check_not_same_file,
    describe_error, open_as_pdf, output_path_for)

# Nama lama tetap tersedia.
OCRCancelled = OperationCancelled
OCRError = UserError

IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".tif", ".tiff", ".bmp", ".webp"}
SUPPORTED_EXTS = {".pdf"} | IMAGE_EXTS

PROBE_DPI = 150  # DPI untuk uji orientasi: cukup terbaca, jauh lebih cepat dari OCR penuh

# Kata (>= 3 huruf) yang sangat sering muncul di dokumen Indonesia/Inggris. Teks
# yang terbaca terbalik/miring hampir tidak pernah menghasilkan kata-kata ini.
# Kata 2 huruf (di, ke, of, ...) sengaja tidak dipakai: sering muncul kebetulan
# dari potongan teks acak hasil OCR halaman miring.
COMMON_WORDS = frozenset("""
yang dan dari untuk dengan pada ini itu dalam tidak akan atau oleh adalah
sebagai juga ada karena telah sudah dapat bisa harus kami kita saya anda mereka
tersebut bahwa tahun hari bulan tanggal nomor serta agar jika maka lebih para
secara antara sampai hingga setelah sebelum belum masih baik baru satu dua tiga
kepada bagi tentang perlu hal hasil laporan kondisi nama alamat jumlah halaman
surat pasal ayat kantor bapak ibu sesuai terhadap atas bawah dll tgl
the and that for was with not this are from which but have had they you were
their one all can has there been more when will would who date page report
name number shall may should must other such any each these than into also
our your its about after before between under over total
""".split())


def app_dir():
    """Folder tempat exe (saat dibundel) atau script ini berada."""
    if getattr(sys, "frozen", False):
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.abspath(__file__))


def tessdata_dir():
    return os.path.join(app_dir(), "tessdata")


def available_languages():
    """Kode bahasa dari file *.traineddata di folder tessdata (kecuali osd)."""
    folder = tessdata_dir()
    if not os.path.isdir(folder):
        return []
    langs = [f[: -len(".traineddata")] for f in os.listdir(folder)
             if f.endswith(".traineddata")]
    return sorted(l for l in langs if l != "osd")


def default_output_path(input_path, output_dir=None):
    return output_path_for(input_path, "_OCR", output_dir)


def _ocr_page_bytes(page, dpi, angle, lang, tessdata):
    """Render halaman (diputar `angle` derajat) lalu OCR → PDF 1 halaman (bytes)."""
    zoom = dpi / 72
    pix = page.get_pixmap(matrix=pymupdf.Matrix(zoom, zoom).prerotate(angle))
    # DPI disimpan di pixmap agar halaman hasil OCR berukuran sama dengan aslinya.
    pix.set_dpi(dpi, dpi)
    return pix.pdfocr_tobytes(compress=True, language=lang, tessdata=tessdata)


def _pdf_text(pdf_bytes):
    with pymupdf.open("pdf", pdf_bytes) as doc:
        return doc[0].get_text()


def _text_score(text):
    """Seberapa 'masuk akal' teks hasil OCR: kata umum bernilai tinggi,
    kata huruf >= 3 karakter bernilai 1. Teks dari halaman miring berisi
    potongan pendek acak, teks terbalik berisi kata yang tidak dikenal."""
    words = re.findall(r"[^\W\d_]+", text.lower())
    common = sum(1 for w in words if w in COMMON_WORDS)
    return 5 * common + sum(1 for w in words if len(w) >= 3), common, len(words)


def _looks_upright(text):
    _, common, total = _text_score(text)
    return common >= 3 and common >= 0.1 * total


def _looks_like_upright_data(text):
    """Tabel/formulir tegak: banyak token angka/kode utuh (mis. 'D1-K-401', '3.1').
    Halaman miring hanya menghasilkan digit tunggal yang tercecer."""
    tokens = text.split()
    data = sum(1 for t in tokens if len(t) >= 3 and any(c.isdigit() for c in t))
    return data >= 8 and data >= 0.2 * len(tokens)


def _detect_rotation(page, dpi, lang, tessdata, upright_text):
    """Sudut putar (0/90/180/270) yang membuat teks halaman paling terbaca."""
    if (not upright_text.strip() or _looks_upright(upright_text)
            or _looks_like_upright_data(upright_text)):
        return 0
    probe_dpi = min(dpi, PROBE_DPI)
    upright_score = _text_score(upright_text)[0]
    # Teks terbalik masih terbaca sebagai baris panjang; teks miring terpecah
    # menjadi potongan 1 token per baris. Coba sudut yang paling mungkin dulu.
    lines = [l for l in upright_text.splitlines() if l.strip()]
    tokens_per_line = len(upright_text.split()) / max(len(lines), 1)
    order = (180, 90, 270) if tokens_per_line >= 3 else (90, 270, 180)
    best, best_score = 0, upright_score
    for angle in order:
        score, common, _ = _text_score(_pdf_text(
            _ocr_page_bytes(page, probe_dpi, angle, lang, tessdata)))
        # Hanya putar bila jelas lebih baik dan berisi kata nyata, agar halaman
        # tegak (atau berbahasa selain Indonesia/Inggris) tidak ikut diputar.
        if (common >= 2 and score > best_score and score >= 1.5 * upright_score
                and score >= upright_score + 3):
            best, best_score = angle, score
            if common >= 3:  # sudah jelas terbaca, tidak perlu coba sudut lain
                break
    return best


def ocr_pdf(input_path, output_path, languages=("ind", "eng"), dpi=300,
            skip_text_pages=True, auto_rotate=True, progress_cb=None,
            is_cancelled=None):
    """OCR satu file. progress_cb(halaman_selesai, total_halaman, info)."""
    if not languages:
        raise InvalidInputError("Pilih minimal satu bahasa.")
    if dpi <= 0:
        raise InvalidInputError("DPI harus lebih besar dari nol.")
    check_not_same_file(input_path, output_path)

    tessdata = tessdata_dir()
    missing = [l for l in languages
               if not os.path.isfile(os.path.join(tessdata, f"{l}.traineddata"))]
    if missing:
        raise MissingFileError(
            f"Data bahasa tidak ditemukan di {tessdata}: {', '.join(missing)}")
    check_input_exists(input_path)
    lang = "+".join(languages)

    src = open_as_pdf(input_path)
    try:
        out = pymupdf.open()
        total = src.page_count
        skipped = rotated = 0
        try:
            for i, page in enumerate(src):
                if is_cancelled and is_cancelled():
                    raise OCRCancelled()
                try:
                    if skip_text_pages and page.get_text().strip():
                        out.insert_pdf(src, from_page=i, to_page=i)
                        skipped += 1
                        info = f"halaman {i + 1}: sudah berisi teks, dilewati"
                    else:
                        ocr_bytes = _ocr_page_bytes(page, dpi, 0, lang, tessdata)
                        angle = 0
                        if auto_rotate:
                            angle = _detect_rotation(
                                page, dpi, lang, tessdata, _pdf_text(ocr_bytes))
                            if angle:
                                ocr_bytes = _ocr_page_bytes(
                                    page, dpi, angle, lang, tessdata)
                                rotated += 1
                        with pymupdf.open("pdf", ocr_bytes) as ocr_page:
                            out.insert_pdf(ocr_page)
                        del ocr_bytes
                        info = f"halaman {i + 1}: OCR selesai"
                        if angle:
                            info += f" (orientasi diperbaiki, diputar {angle}°)"
                except (RuntimeError, pymupdf.mupdf.FzErrorBase) as e:
                    raise InvalidInputError(
                        f"Halaman {i + 1} rusak atau tidak bisa dibaca.") from e
                if progress_cb:
                    progress_cb(i + 1, total, info)

            out.set_metadata({**(src.metadata or {}), "producer": "File-Tools Portable"})
            atomic_save(out, output_path, garbage=3, deflate=True)
        finally:
            out.close()
    finally:
        src.close()
    return {"pages": total, "skipped": skipped, "rotated": rotated,
            "output": output_path}
