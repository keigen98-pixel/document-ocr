"""Kompres video ke MP4 (H.264 + AAC) dengan 3 level, memakai ffmpeg bawaan
paket imageio-ffmpeg. Hasil hanya disimpan bila lebih kecil dari aslinya."""
import os
import re
import subprocess
import sys
import tempfile

import imageio_ffmpeg

from pdf_common import (TEMP_PREFIX, InvalidInputError, OperationCancelled,
                        check_input_exists, commit_temp, discard_temp, unique_path)

SUPPORTED_EXTS = {".mp4", ".mov", ".m4v", ".mkv", ".avi", ".wmv", ".webm", ".3gp",
                  ".mts", ".flv"}

# crf: makin besar makin kecil filenya; max_side: sisi terpanjang (px), None = tetap.
LEVELS = {
    "low": {"label": "Low – ringan",
            "description": "Resolusi tetap, kualitas hampir sama dengan asli.",
            "crf": 23, "max_side": None, "audio": "128k"},
    "medium": {"label": "Medium",
               "description": "Maksimal Full HD (1080p). Seimbang ukuran & kualitas.",
               "crf": 27, "max_side": 1920, "audio": "128k"},
    "high": {"label": "High – kuat",
             "description": "Maksimal HD (720p). Ukuran paling kecil, cocok untuk "
                            "WhatsApp/email.",
             "crf": 30, "max_side": 1280, "audio": "96k"},
}
_NO_WINDOW = 0x08000000 if sys.platform == "win32" else 0  # tanpa jendela konsol


def default_output_path(input_path, output_dir=None):
    """`video.mov` → `<folder>/video_kompres.mp4`."""
    base = os.path.splitext(os.path.basename(input_path))[0]
    return os.path.join(output_dir or os.path.dirname(input_path), f"{base}_kompres.mp4")


def _ffmpeg():
    return imageio_ffmpeg.get_ffmpeg_exe()


def probe_duration(path):
    """Durasi video dalam detik; InvalidInputError bila bukan video."""
    info = subprocess.run([_ffmpeg(), "-hide_banner", "-i", path],
                          capture_output=True, text=True, errors="replace",
                          stdin=subprocess.DEVNULL, creationflags=_NO_WINDOW).stderr
    if not re.search(r"Stream #\S+.*: Video:", info):
        raise InvalidInputError("File rusak atau bukan video yang didukung.")
    m = re.search(r"Duration: (\d+):(\d+):([\d.]+)", info)
    return int(m[1]) * 3600 + int(m[2]) * 60 + float(m[3]) if m else 0


def _scale_filter(max_side):
    # Batasi sisi terpanjang (potret/lanskap), dimensi selalu genap untuk H.264.
    m = max_side or 100_000
    return (f"scale=w='if(gte(iw,ih),trunc(min(iw,{m})/2)*2,-2)'"
            f":h='if(gte(iw,ih),-2,trunc(min(ih,{m})/2)*2)'")


def compress_video(input_path, output_path, level="medium", progress_cb=None,
                   is_cancelled=None):
    """Kompres ke MP4. `output_path` boleh sama dengan `input_path` (timpa); bila
    ekstensi asli bukan .mp4, hasil disimpan sebagai .mp4 lalu file asli dihapus.
    Kembalikan {original, compressed, output (None bila tidak lebih kecil)}."""
    check_input_exists(input_path)
    cfg = LEVELS[level]
    original = os.path.getsize(input_path)
    duration = probe_duration(input_path)
    replace_original = os.path.normcase(os.path.abspath(output_path)) == \
        os.path.normcase(os.path.abspath(input_path))
    if replace_original and os.path.splitext(input_path)[1].lower() != ".mp4":
        output_path = unique_path(os.path.splitext(input_path)[0] + ".mp4")

    out_dir = os.path.dirname(os.path.abspath(output_path))
    os.makedirs(out_dir, exist_ok=True)
    fd, temp_path = tempfile.mkstemp(prefix=TEMP_PREFIX, suffix=".mp4", dir=out_dir)
    os.close(fd)
    cmd = [_ffmpeg(), "-hide_banner", "-nostdin", "-loglevel", "error", "-y",
           "-i", input_path, "-map", "0:v:0", "-map", "0:a:0?",
           "-vf", _scale_filter(cfg["max_side"]),
           "-c:v", "libx264", "-preset", "medium", "-crf", str(cfg["crf"]),
           "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", cfg["audio"],
           "-map_metadata", "0", "-movflags", "+faststart",
           "-progress", "pipe:1", "-nostats", temp_path]
    try:
        with tempfile.TemporaryFile() as err, subprocess.Popen(
                cmd, stdout=subprocess.PIPE, stderr=err, stdin=subprocess.DEVNULL,
                text=True, creationflags=_NO_WINDOW) as proc:
            try:
                for line in proc.stdout:
                    if is_cancelled and is_cancelled():
                        raise OperationCancelled()
                    key, _, val = line.strip().partition("=")
                    if progress_cb and duration and key == "out_time_us" and val.isdigit():
                        progress_cb(min(int(int(val) / 1e4 / duration), 100), 100,
                                    "mengompres video")
            except BaseException:
                proc.kill()  # Popen.__exit__ menunggu proses selesai
                raise
            proc.wait()
            if proc.returncode != 0:
                err.seek(0)
                last = err.read().decode(errors="replace").strip().splitlines()
                raise InvalidInputError("Video gagal diproses"
                                        + (f": {last[-1]}" if last else "."))
        compressed = os.path.getsize(temp_path)
        if compressed >= original:
            discard_temp(temp_path)
            return {"original": original, "compressed": original, "output": None}
        commit_temp(temp_path, output_path)
    except BaseException:
        discard_temp(temp_path)
        raise
    if replace_original and output_path != input_path:
        os.remove(input_path)
    return {"original": original, "compressed": compressed, "output": output_path}
