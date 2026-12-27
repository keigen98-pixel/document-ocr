"""Kembalikan hasil kompres yang tercampur di satu folder ke struktur subfolder asal.

Pakai:  python kembalikan_hasil.py <folder sumber> <folder hasil> [--samping-asli] [--jalankan]

Tanpa --jalankan hanya menampilkan rencana (tidak ada file dipindah).
Default: hasil disusun ulang di <folder hasil>/<subfolder asal>/.
--samping-asli: hasil dipindah ke samping file aslinya.
Nama kembar (foto_kompres (2).jpg) dicocokkan lewat kemiripan isi gambar.
"""
import os
import re
import shutil
import sys

from PIL import Image, ImageOps

from image_compress import SUPPORTED_EXTS as IMAGE_EXTS
from pdf_common import find_files, unique_path

NAME_RE = re.compile(r"^(.*)_kompres(?: \(\d+\))?(\.[^.]+)$", re.IGNORECASE)


def thumb(path):
    with Image.open(path) as img:
        return ImageOps.exif_transpose(img).convert("L").resize((16, 16))


def distance(a, b):
    return sum(abs(x - y) for x, y in zip(a.getdata(), b.getdata())) / 256


def plan(src, out):
    originals = {}
    for p in find_files(src, IMAGE_EXTS | {".pdf"}):
        base = os.path.splitext(os.path.basename(p))[0].lower()
        originals.setdefault(base, []).append(p)
    moves, problems = [], []
    for name in sorted(os.listdir(out)):
        path = os.path.join(out, name)
        m = NAME_RE.match(name)
        if not (m and os.path.isfile(path)):
            continue
        cands = originals.get(m.group(1).lower(), [])
        if len(cands) > 1 and m.group(2).lower() in IMAGE_EXTS:
            t = thumb(path)
            scored = sorted((distance(t, thumb(c)), c) for c in cands)
            # shortcut: jarak 16x16 abu-abu; foto yang nyaris identik bisa tertukar
            if scored[1][0] - scored[0][0] > 2:
                cands = [scored[0][1]]
        if len(cands) != 1:
            problems.append((name, f"{len(cands)} kandidat asli"))
            continue
        moves.append((path, cands[0], f"{m.group(1)}_kompres{m.group(2)}"))
    return moves, problems


def main(argv):
    args = [a for a in argv if not a.startswith("--")]
    if len(args) != 2:
        print(__doc__)
        return 2
    src, out = map(os.path.abspath, args)
    beside, run = "--samping-asli" in argv, "--jalankan" in argv
    moves, problems = plan(src, out)
    for path, orig, new_name in moves:
        folder = os.path.dirname(orig) if beside else os.path.join(
            out, os.path.relpath(os.path.dirname(orig), src))
        target = os.path.join(folder, new_name)
        if os.path.normcase(target) == os.path.normcase(path):
            continue  # sudah di tempatnya
        target = unique_path(target)
        print(f"{os.path.basename(path)}  ->  {target}")
        if run:
            os.makedirs(folder, exist_ok=True)
            shutil.move(path, target)
    for name, why in problems:
        print(f"TIDAK DIPINDAH: {name} ({why})")
    print(f"\n{len(moves)} file {'dipindah' if run else 'akan dipindah'}, "
          f"{len(problems)} tidak bisa dicocokkan.")
    if not run:
        print("Belum ada yang dipindah. Tambahkan --jalankan untuk memindahkan.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
