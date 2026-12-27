"""Helper bersama untuk semua fitur File-Tools: error, buka file, simpan aman."""
import errno
import os
import tempfile

import pymupdf

TEMP_PREFIX = ".pdf-tools-"  # file sementara saat menyimpan hasil


class OperationCancelled(Exception):
    pass


class UserError(Exception):
    """Kesalahan yang pesannya sudah siap ditampilkan ke pengguna."""


class InvalidInputError(UserError, ValueError):
    pass


class MissingFileError(UserError, FileNotFoundError):
    pass


def describe_error(exc):
    """Ubah exception menjadi pesan singkat berbahasa Indonesia untuk pengguna."""
    if isinstance(exc, UserError):
        return str(exc)
    if isinstance(exc, PermissionError):
        return ("Tidak bisa menyimpan hasil: file sedang dibuka program lain "
                "atau folder tidak bisa ditulis.")
    if isinstance(exc, MemoryError):
        return "Memori tidak cukup. Coba pilih kualitas (DPI) yang lebih rendah."
    if isinstance(exc, OSError) and exc.errno == errno.ENOSPC:
        return "Ruang disk penuh."
    if isinstance(exc, FileNotFoundError):
        return "File atau folder tidak ditemukan."
    return f"Kesalahan tak terduga ({type(exc).__name__}): {exc}"


def unique_path(path):
    """Tambahkan (2), (3), ... bila file sudah ada agar tidak menimpa."""
    if not os.path.exists(path):
        return path
    base, ext = os.path.splitext(path)
    n = 2
    while os.path.exists(f"{base} ({n}){ext}"):
        n += 1
    return f"{base} ({n}){ext}"


def find_files(folder, exts):
    """Semua file berekstensi `exts` di `folder` dan subfoldernya, urut nama."""
    found = []
    for root, dirs, names in os.walk(folder):
        dirs.sort()
        found += [os.path.join(root, n) for n in sorted(names, key=str.lower)
                  if os.path.splitext(n)[1].lower() in exts
                  and not n.startswith(TEMP_PREFIX)]
    return found


def output_path_for(input_path, suffix, output_dir=None):
    """`laporan.pdf` + `_OCR` → `<folder>/laporan_OCR.pdf`."""
    base, _ = os.path.splitext(os.path.basename(input_path))
    folder = output_dir or os.path.dirname(input_path)
    return os.path.join(folder, f"{base}{suffix}.pdf")


def check_not_same_file(input_path, output_path):
    input_abs = os.path.normcase(os.path.abspath(input_path))
    output_abs = os.path.normcase(os.path.abspath(output_path))
    if input_abs == output_abs or (
            os.path.exists(input_path) and os.path.exists(output_path)
            and os.path.samefile(input_path, output_path)):
        raise InvalidInputError("File hasil tidak boleh sama dengan file sumber.")


def check_input_exists(input_path):
    if not os.path.isfile(input_path):
        raise MissingFileError(
            "File tidak ditemukan (mungkin sudah dipindah atau dihapus).")


def open_as_pdf(path):
    """Buka PDF atau gambar (gambar dikonversi ke PDF). Menolak PDF terkunci."""
    try:
        doc = pymupdf.open(path)
    except (RuntimeError, pymupdf.mupdf.FzErrorBase):
        doc = None
    if doc is None:
        # Dilempar di luar blok except: traceback error asli ikut menahan file
        # yang gagal dibuka sehingga file tetap terkunci di Windows.
        raise InvalidInputError("File rusak atau bukan PDF/gambar yang didukung.")
    if not doc.is_pdf:
        image_doc = doc
        try:
            # Gambar (atau format lain) dikonversi dulu ke PDF.
            doc = pymupdf.open("pdf", image_doc.convert_to_pdf())
        finally:
            image_doc.close()
    if doc.needs_pass:
        doc.close()
        raise InvalidInputError("PDF terkunci password.")
    return doc


def save_to_temp(doc, output_path, **save_opts):
    """Simpan ke file sementara di folder tujuan; kembalikan path-nya.
    Pemanggil wajib memanggil `commit_temp` atau `discard_temp`."""
    output_dir = os.path.dirname(os.path.abspath(output_path))
    os.makedirs(output_dir, exist_ok=True)
    fd, temp_path = tempfile.mkstemp(prefix=TEMP_PREFIX, suffix=".pdf",
                                     dir=output_dir)
    os.close(fd)
    try:
        doc.save(temp_path, **save_opts)
    except BaseException:
        discard_temp(temp_path)
        raise
    return temp_path


def commit_temp(temp_path, output_path):
    """Ganti file tujuan dengan file sementara (atomik); bersihkan bila gagal."""
    try:
        os.replace(temp_path, output_path)
    finally:
        discard_temp(temp_path)


def discard_temp(temp_path):
    if os.path.exists(temp_path):
        os.remove(temp_path)


def atomic_save(doc, output_path, **save_opts):
    """Simpan tanpa pernah meninggalkan file setengah jadi di `output_path`."""
    commit_temp(save_to_temp(doc, output_path, **save_opts), output_path)
