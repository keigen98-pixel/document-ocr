"""Cari file duplikat berdasarkan nama, ekstensi, dan/atau isi (hash SHA-256)."""
import csv
import hashlib
import os
import re
import shutil
from collections import defaultdict

from pdf_common import TEMP_PREFIX, OperationCancelled, unique_path

TYPE_FILTERS = {
    "Semua file": None,
    "Gambar": {".jpg", ".jpeg", ".png", ".webp", ".gif", ".bmp", ".tif", ".tiff",
               ".heic", ".heif"},
    "PDF": {".pdf"},
    "Dokumen Office / teks": {".doc", ".docx", ".xls", ".xlsx", ".ppt", ".pptx",
                              ".txt", ".csv"},
    "Video": {".mp4", ".mov", ".avi", ".mkv", ".wmv"},
    "Audio": {".mp3", ".wav", ".m4a", ".flac", ".aac"},
}
KEEP_RULES = {
    "Terlama": lambda p: os.path.getmtime(p),
    "Terbaru": lambda p: -os.path.getmtime(p),
    "Path terpendek": lambda p: (len(p), p.lower()),
}
# "foto (2)", "foto - Copy", "foto - Salinan (3)" → "foto"
COPY_SUFFIX_RE = re.compile(r"(\s*\(\d+\)|\s*-\s*(copy|salinan)(\s*\(\d+\))?)+$",
                            re.IGNORECASE)


def scan(folders, exts=None):
    """{path: folder_asal} semua file (>0 byte) di `folders` dan subfoldernya."""
    roots = {}
    for root in folders:
        root = os.path.normpath(root)
        for d, dirs, names in os.walk(root):
            dirs.sort()
            for n in sorted(names, key=str.lower):
                p = os.path.join(d, n)
                if (n.startswith(TEMP_PREFIX) or p in roots
                        or (exts and os.path.splitext(n)[1].lower() not in exts)):
                    continue
                try:
                    if os.path.getsize(p):
                        roots[p] = root
                except OSError:  # file hilang/terkunci saat dipindai
                    pass
    return roots


def file_hash(path, is_cancelled=None):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while chunk := f.read(1024 * 1024):
            if is_cancelled and is_cancelled():
                raise OperationCancelled()
            h.update(chunk)
    return h.hexdigest()


def find_duplicates(paths, by_name=False, by_ext=False, by_hash=True,
                    ignore_copy_suffix=False, progress_cb=None, is_cancelled=None):
    """Kelompok file (list of list) yang cocok pada semua kriteria terpilih."""
    if not (by_name or by_hash):
        raise ValueError("Pilih minimal kriteria nama atau isi file.")
    groups = defaultdict(list)
    for p in paths:
        stem, ext = os.path.splitext(os.path.basename(p))
        if ignore_copy_suffix:
            stem = COPY_SUFFIX_RE.sub("", stem)
        key = (stem.lower() if by_name else None, ext.lower() if by_ext else None,
               os.path.getsize(p) if by_hash else None)  # beda ukuran = pasti beda isi
        groups[key].append(p)
    found = [g for g in groups.values() if len(g) > 1]
    if not by_hash:
        return found

    total, done, result = sum(map(len, found)), 0, []
    for g in found:
        by_digest = defaultdict(list)
        for p in g:
            try:
                by_digest[file_hash(p, is_cancelled)].append(p)
            except OSError:
                pass
            done += 1
            if progress_cb:
                progress_cb(done, total, os.path.basename(p))
        result += [x for x in by_digest.values() if len(x) > 1]
    return result


def order_group(group, rule):
    """Urutkan kelompok: elemen pertama = file yang disimpan."""
    return sorted(group, key=KEEP_RULES[rule])


def move_duplicates(groups, dest, roots):
    """Pindahkan semua kecuali elemen pertama tiap kelompok ke `dest`, dengan
    struktur folder asal. Catat ke `dest/daftar_pindahan.csv` agar bisa dikembalikan.
    Kembalikan (jumlah_dipindah, [(path, pesan_error)])."""
    os.makedirs(dest, exist_ok=True)
    moved, errors = 0, []
    log_path = os.path.join(dest, "daftar_pindahan.csv")
    new_log = not os.path.exists(log_path)
    with open(log_path, "a", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        if new_log:
            w.writerow(["lokasi_asli", "lokasi_baru"])
        for g in groups:
            for p in g[1:]:
                root = roots[p]
                rel = os.path.relpath(p, root)
                target = unique_path(os.path.join(
                    dest, os.path.basename(root) or "drive", rel))
                try:
                    os.makedirs(os.path.dirname(target), exist_ok=True)
                    shutil.move(p, target)
                except OSError as e:
                    errors.append((p, str(e)))
                    continue
                w.writerow([p, target])
                moved += 1
    return moved, errors


def write_report(groups, path):
    with open(path, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(["grup", "status", "path", "ukuran_byte"])
        for i, g in enumerate(groups, 1):
            for j, p in enumerate(g):
                w.writerow([i, "disimpan" if j == 0 else "duplikat", p,
                            os.path.getsize(p)])
