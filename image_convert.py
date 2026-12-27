"""Ubah format gambar. EXIF (tanggal, kamera, GPS) dan profil warna dipertahankan."""
import io
import os

from PIL import Image, ImageCms, ImageOps

from image_compress import open_image, save_bytes
from pdf_common import InvalidInputError, check_input_exists, unique_path

# Jenis yang bisa dideteksi: label → ekstensi.
SOURCE_TYPES = {
    "JPG": {".jpg", ".jpeg", ".jfif"},
    "PNG": {".png"},
    "WebP": {".webp"},
    "HEIC": {".heic", ".heif"},
    "AVIF": {".avif"},
    "TIFF": {".tif", ".tiff"},
    "BMP": {".bmp"},
    "GIF": {".gif"},
}
# Format tujuan: label → (format Pillow, ekstensi, opsi simpan).
TARGETS = {
    "JPG": ("JPEG", ".jpg", {"quality": 92, "optimize": True}),
    "PNG": ("PNG", ".png", {"optimize": True}),
    "WebP": ("WEBP", ".webp", {"quality": 90}),
    "HEIC": ("HEIF", ".heic", {"quality": 70}),  # skala HEIC beda, lihat image_compress
    "TIFF": ("TIFF", ".tif", {"compression": "tiff_lzw"}),
    "BMP": ("BMP", ".bmp", {}),
}
_READABLE = {"JPEG", "PNG", "WEBP", "HEIF", "AVIF", "TIFF", "BMP", "GIF"}
# Tag EXIF yang dibawa; tag struktur file (mis. offset strip TIFF) tidak boleh ikut.
_KEEP_EXIF = {270, 271, 272, 305, 306, 315, 33432, 0x8769, 0x8825}


def default_output_path(input_path, target, output_dir=None):
    """`foto.heic` + "JPG" → `<folder>/foto.jpg`."""
    base = os.path.splitext(os.path.basename(input_path))[0]
    return os.path.join(output_dir or os.path.dirname(input_path),
                        base + TARGETS[target][1])


def _exif_bytes(src):
    try:
        exif = src.getexif()
        for tag in set(exif) - _KEEP_EXIF:
            del exif[tag]
        return exif.tobytes() if len(exif) else b""
    except Exception:  # EXIF rusak tidak boleh menggagalkan konversi gambarnya
        return b""


def _prepare(img, fmt):
    """Sesuaikan mode warna dengan format tujuan; kembalikan (gambar, profil ICC)."""
    icc = img.info.get("icc_profile")
    if img.mode == "CMYK" and icc:
        try:
            img = ImageCms.profileToProfile(img, io.BytesIO(icc),
                                            ImageCms.createProfile("sRGB"),
                                            outputMode="RGB")
        except ImageCms.PyCMSError:
            pass  # profil rusak: konversi biasa di bawah
        icc = None
    if img.mode in ("I", "F"):
        raise InvalidInputError("Gambar 32-bit tidak didukung.")
    if img.mode.startswith("I;16"):
        if fmt not in ("PNG", "TIFF"):  # convert("L") langsung memotong, bukan menskala
            img = img.point(lambda v: v * (1 / 256)).convert("L")
    elif img.has_transparency_data:
        img = img.convert("RGBA")
        if fmt in ("JPEG", "BMP"):  # tanpa transparansi: beri latar putih
            white = Image.new("RGBA", img.size, "white")
            img = Image.alpha_composite(white, img).convert("RGB")
    elif img.mode == "1":
        img = img.convert("L")
    elif img.mode not in ("L", "RGB"):
        img = img.convert("RGB")
    space = b"RGB " if img.mode.startswith("RGB") else b"GRAY"
    return img, icc if icc and icc[16:20] == space else None


def convert_image(input_path, output_path, target):
    """Ubah ke `target`. Bila `output_path` sama dengan `input_path` (timpa), hasil
    disimpan dengan ekstensi baru lalu file asli dihapus.
    Kembalikan {'original', 'converted', 'output'}; output None bila gambar memang
    sudah berformat itu (tidak ada file yang ditulis)."""
    check_input_exists(input_path)
    fmt, ext, options = TARGETS[target]
    original = os.path.getsize(input_path)
    with open_image(input_path) as src:
        src_fmt = "JPEG" if src.format == "MPO" else src.format
        if src_fmt == fmt:
            return {"original": original, "converted": original, "output": None}
        if src_fmt not in _READABLE:
            raise InvalidInputError(f"Isi file berformat {src_fmt}, tidak didukung.")
        frames = getattr(src, "n_frames", 1)
        if frames > 1 and src.format not in ("MPO", "HEIF"):
            raise InvalidInputError(f"Berisi {frames} halaman/frame (animasi atau scan "
                                    "multi-halaman); dilewati agar isinya tidak hilang.")
        img = ImageOps.exif_transpose(src)
        img.load()
        # Setelah transpose: fungsi ini membuang tag orientasi dari `src`.
        exif = _exif_bytes(src) if fmt != "BMP" else b""
    img, icc = _prepare(img, fmt)
    img.info = {k: v for k, v in img.info.items() if k == "nclx_profile"}
    if exif:
        options = {**options, "exif": exif}
        options.pop("compression", None)  # enkoder TIFF terkompresi tak bisa menulis EXIF
    if icc:
        options = {**options, "icc_profile": icc}
    buf = io.BytesIO()
    try:
        img.save(buf, fmt, **options)
    except (OSError, ValueError, RuntimeError) as e:
        raise InvalidInputError(f"Gambar ini tidak bisa disimpan sebagai {target} "
                                f"({img.width}×{img.height} px).") from e

    same = os.path.normcase(os.path.abspath(output_path)) == \
        os.path.normcase(os.path.abspath(input_path))
    # Ekstensi asli bisa sudah benar walau isinya beda (HEIC bernama .jpg): timpa langsung.
    remove_original = same and os.path.splitext(input_path)[1].lower() != ext
    if remove_original:
        output_path = unique_path(os.path.splitext(input_path)[0] + ext)
    save_bytes(buf.getvalue(), output_path)
    if remove_original:
        os.remove(input_path)
    return {"original": original, "converted": buf.tell(), "output": output_path}
