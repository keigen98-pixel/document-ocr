"""Kompres gambar (JPG/PNG/WebP/HEIC) dengan 3 level; format file tetap sama.

Orientasi EXIF diterapkan ke piksel lalu metadata dibuang (profil warna ICC
dipertahankan). Hasil hanya ditulis bila lebih kecil dari aslinya, sehingga
mode timpa tidak pernah memperbesar file.
"""
import io
import os
import tempfile
from contextlib import contextmanager

from PIL import Image, ImageOps
from pillow_heif import register_heif_opener

from pdf_common import (
    TEMP_PREFIX, InvalidInputError, check_input_exists, commit_temp, discard_temp)

register_heif_opener()  # Pillow jadi bisa baca/tulis HEIC

SUPPORTED_EXTS = {".jpg", ".jpeg", ".png", ".webp", ".heic", ".heif"}

# quality: kualitas JPEG/WebP (PNG selalu lossless); heic_quality: skala HEIC beda,
# angka ini setara secara visual (PSNR) dengan kualitas JPEG-nya; max_side: sisi
# terpanjang dalam piksel, None = ukuran tidak diubah.
LEVELS = {
    "low": {
        "label": "Low – ringan",
        "description": "Kualitas 85, ukuran gambar tetap. Hampir tidak terlihat bedanya.",
        "quality": 85, "heic_quality": 60, "max_side": None,
    },
    "medium": {
        "label": "Medium",
        "description": "Kualitas 75, maksimal 2560 px. Cocok untuk email/dokumen.",
        "quality": 75, "heic_quality": 45, "max_side": 2560,
    },
    "high": {
        "label": "High – kuat",
        "description": "Kualitas 60, maksimal 1600 px. Ukuran paling kecil, cocok "
                       "untuk upload/WhatsApp.",
        "quality": 60, "heic_quality": 35, "max_side": 1600,
    },
}


def default_output_path(input_path, output_dir=None):
    """`foto.jpg` → `<folder>/foto_kompres.jpg`."""
    base, ext = os.path.splitext(os.path.basename(input_path))
    folder = output_dir or os.path.dirname(input_path)
    return os.path.join(folder, f"{base}_kompres{ext}")


@contextmanager
def open_image(path):
    """Image.open yang mengubah error file rusak menjadi pesan untuk pengguna."""
    try:
        with Image.open(path) as src:
            yield src
    except InvalidInputError:
        raise
    except (OSError, SyntaxError, ValueError, RuntimeError) as e:  # HEIC rusak: ValueError
        raise InvalidInputError("File rusak atau bukan gambar yang didukung.") from e


def save_bytes(data, output_path):
    """Tulis ke file sementara lalu ganti atomik: file lama aman bila gagal di tengah."""
    out_dir = os.path.dirname(os.path.abspath(output_path))
    os.makedirs(out_dir, exist_ok=True)
    fd, temp_path = tempfile.mkstemp(prefix=TEMP_PREFIX,
                                     suffix=os.path.splitext(output_path)[1],
                                     dir=out_dir)
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(data)
    except BaseException:
        discard_temp(temp_path)
        raise
    commit_temp(temp_path, output_path)


def _encode(img, fmt, cfg):
    buf = io.BytesIO()
    quality = cfg["quality"]
    extra = {}
    if img.info.get("icc_profile"):
        extra["icc_profile"] = img.info["icc_profile"]
    if fmt == "JPEG":
        if img.mode not in ("RGB", "L", "CMYK"):
            img = img.convert("RGB")  # JPEG tidak punya transparansi
        img.save(buf, "JPEG", quality=quality, optimize=True, progressive=True,
                 **extra)
    elif fmt == "PNG":
        img.save(buf, "PNG", optimize=True, **extra)
    elif fmt == "HEIF":
        # Plugin HEIF ikut menyimpan EXIF/GPS dari img; salinan ini hanya membawa warna.
        img = img.copy()
        img.info = {k: v for k, v in img.info.items()
                    if k in ("icc_profile", "nclx_profile")}
        img.save(buf, "HEIF", quality=cfg["heic_quality"])
    else:
        img.save(buf, "WEBP", quality=quality, method=6, **extra)
    return buf.getvalue()


def compress_image(input_path, output_path, level="medium"):
    """Kompres satu gambar. `output_path` boleh sama dengan `input_path` (timpa).
    Kembalikan {'original', 'compressed', 'output'}; output None bila hasil
    tidak lebih kecil (tidak ada file yang ditulis)."""
    if level not in LEVELS:
        raise InvalidInputError(f"Level kompresi tidak dikenal: {level}")
    check_input_exists(input_path)
    if os.path.splitext(input_path)[1].lower() not in SUPPORTED_EXTS:
        raise InvalidInputError("Format tidak didukung (hanya JPG, PNG, WebP, HEIC).")
    cfg = LEVELS[level]
    original = os.path.getsize(input_path)
    with open_image(input_path) as src:
        # MPO = JPEG multi-gambar dari kamera/HP; hanya gambar utama yang disimpan.
        fmt = "JPEG" if src.format == "MPO" else src.format
        img = ImageOps.exif_transpose(src)
        img.load()
    if fmt not in ("JPEG", "PNG", "WEBP", "HEIF"):
        raise InvalidInputError(f"Isi file berformat {fmt}, bukan JPG/PNG/WebP/HEIC.")
    if cfg["max_side"] and max(img.size) > cfg["max_side"]:
        img.thumbnail((cfg["max_side"], cfg["max_side"]), Image.LANCZOS)
    data = _encode(img, fmt, cfg)
    if len(data) >= original:
        return {"original": original, "compressed": original, "output": None}
    save_bytes(data, output_path)
    return {"original": original, "compressed": len(data), "output": output_path}
