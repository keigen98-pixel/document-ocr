"""Kompres PDF dengan 3 level: low (ringan), medium, high (kuat).

Semua level: kompresi lossless + font dirampingkan. Medium/high juga menurunkan
resolusi gambar berwarna/abu-abu dan mengompres ulang ke JPEG. Lapisan teks
(termasuk hasil OCR) tidak diubah.
"""
import os

import pymupdf

from pdf_common import (
    InvalidInputError, OperationCancelled, check_input_exists,
    commit_temp, discard_temp, open_as_pdf, output_path_for,
    save_to_temp)

# image: (DPI ambang, DPI target, kualitas JPEG) — None = gambar tidak diubah.
LEVELS = {
    "low": {
        "label": "Low – ringan",
        "description": "Kualitas sama persis, ukuran turun sedikit. Cocok untuk arsip/cetak.",
        "image": None,
    },
    "medium": {
        "label": "Medium",
        "description": "Gambar 150 DPI. Tetap tajam di layar, ukuran turun banyak. "
                       "Cocok untuk email.",
        "image": (200, 150, 75),
    },
    "high": {
        "label": "High – kuat",
        "description": "Gambar 96 DPI. Ukuran paling kecil, gambar agak lembut. "
                       "Cocok untuk upload/WhatsApp.",
        "image": (120, 96, 50),
    },
}

SAVE_OPTIONS = dict(garbage=4, deflate=True, deflate_images=True, deflate_fonts=True,
                    clean=True, use_objstms=1)


def _image_rewriter_options(threshold, target, quality):
    """Opsi MuPDF: subsample BICUBIC agar bisa tepat ke DPI target (metode
    bawaan AVERAGE hanya bisa membagi dua resolusi). Gambar hitam-putih (FAX)
    tidak disentuh: sudah kecil dan teks rusak bila diturunkan resolusinya."""
    m = pymupdf.mupdf
    opts = m.PdfImageRewriterOptions()
    for kind in ("color_lossless", "color_lossy", "gray_lossless", "gray_lossy"):
        setattr(opts, f"{kind}_image_recompress_method", m.FZ_RECOMPRESS_JPEG)
        setattr(opts, f"{kind}_image_recompress_quality", str(quality))
        setattr(opts, f"{kind}_image_subsample_method", m.FZ_SUBSAMPLE_BICUBIC)
        setattr(opts, f"{kind}_image_subsample_threshold", threshold)
        setattr(opts, f"{kind}_image_subsample_to", target)
    return opts


def default_output_path(input_path, output_dir=None):
    return output_path_for(input_path, "_kompres", output_dir)


def compress_pdf(input_path, output_path, level="medium", progress_cb=None,
                 is_cancelled=None):
    """Kompres satu PDF. progress_cb(tahap_selesai, total_tahap, info).

    Hasil hanya disimpan bila lebih kecil dari aslinya; bila tidak,
    `output` bernilai None dan file asli dibiarkan. `output_path` boleh sama
    dengan `input_path` (timpa): file asli baru diganti setelah hasil selesai."""
    if level not in LEVELS:
        raise InvalidInputError(f"Level kompresi tidak dikenal: {level}")
    check_input_exists(input_path)
    if os.path.splitext(input_path)[1].lower() != ".pdf":
        raise InvalidInputError("Hanya file PDF yang bisa dikompres.")
    image = LEVELS[level]["image"]

    steps = ["mengoptimalkan gambar"] if image else []
    steps += ["merampingkan font", "menyimpan"]
    done = 0

    def step_finished(info):
        nonlocal done
        done += 1
        if progress_cb:
            progress_cb(done, len(steps), info)

    def check_cancel():
        if is_cancelled and is_cancelled():
            raise OperationCancelled()

    doc = open_as_pdf(input_path)
    try:
        if image:
            check_cancel()
            try:
                doc.rewrite_images(options=_image_rewriter_options(*image))
            except (RuntimeError, pymupdf.mupdf.FzErrorBase) as e:
                raise InvalidInputError(
                    "Gambar di PDF ini tidak bisa diproses (mungkin rusak).") from e
            step_finished("gambar dioptimalkan")

        check_cancel()
        try:
            doc.subset_fonts()
        except Exception:  # merampingkan font hanya bonus; lanjut bila gagal
            pass
        step_finished("font dirampingkan")

        check_cancel()
        temp_path = save_to_temp(doc, output_path, **SAVE_OPTIONS)
    finally:
        doc.close()

    original = os.path.getsize(input_path)
    compressed = os.path.getsize(temp_path)
    if compressed >= original or (is_cancelled and is_cancelled()):
        discard_temp(temp_path)
        check_cancel()
        output = None
    else:
        commit_temp(temp_path, output_path)
        output = output_path
    step_finished("selesai")
    return {"original": original, "compressed": compressed, "output": output}
