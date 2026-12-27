import os
import re
import subprocess
import tempfile
import unittest

import pdf_common
import video_compress as vc


def make_video(path, size="1920x1080", seconds=2):
    """Video uji ber-bitrate tinggi (crf 5) agar pasti bisa dikompres."""
    subprocess.run([vc._ffmpeg(), "-loglevel", "error", "-y",
                    "-f", "lavfi", "-i", f"testsrc2=size={size}:rate=30",
                    "-f", "lavfi", "-i", "sine=frequency=440",
                    "-t", str(seconds), "-c:v", "libx264", "-crf", "5",
                    "-pix_fmt", "yuv420p", "-c:a", "aac", path], check=True)
    return path


def video_size(path):
    info = subprocess.run([vc._ffmpeg(), "-hide_banner", "-i", path],
                          capture_output=True, text=True).stderr
    m = re.search(r"Video: h264.*?, (\d+)x(\d+)", info)
    return int(m[1]), int(m[2])


class VideoCompressTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp_dir.cleanup)

    def path(self, name):
        return os.path.join(self.temp_dir.name, name)

    def test_high_level_shrinks_to_720p_with_progress(self):
        src = make_video(self.path("klip.mov"))
        out = vc.default_output_path(src)
        self.assertEqual(os.path.basename(out), "klip_kompres.mp4")
        steps = []

        result = vc.compress_video(src, out, "high",
                                   progress_cb=lambda d, t, i: steps.append(d))

        self.assertEqual(result["output"], out)
        self.assertLess(result["compressed"], result["original"])
        self.assertEqual(video_size(out), (1280, 720))
        self.assertGreaterEqual(max(steps), 90)
        self.assertTrue(os.path.exists(src))

    def test_portrait_keeps_orientation(self):
        src = make_video(self.path("hp.mp4"), size="1080x1920", seconds=1)
        out = self.path("hasil.mp4")
        vc.compress_video(src, out, "high")
        self.assertEqual(video_size(out), (720, 1280))

    def test_overwrite_non_mp4_replaces_with_mp4(self):
        src = make_video(self.path("rekaman.mov"), seconds=1)

        result = vc.compress_video(src, src, "medium")

        self.assertEqual(result["output"], self.path("rekaman.mp4"))
        self.assertEqual(os.listdir(self.temp_dir.name), ["rekaman.mp4"])

    def test_cancel_leaves_no_temp(self):
        src = make_video(self.path("a.mp4"), seconds=1)
        with self.assertRaises(pdf_common.OperationCancelled):
            vc.compress_video(src, self.path("b.mp4"), is_cancelled=lambda: True)
        self.assertEqual(os.listdir(self.temp_dir.name), ["a.mp4"])

    def test_invalid_file_rejected(self):
        bad = self.path("rusak.mp4")
        with open(bad, "wb") as f:
            f.write(b"bukan video")
        with self.assertRaises(pdf_common.InvalidInputError):
            vc.compress_video(bad, self.path("x.mp4"))


if __name__ == "__main__":
    unittest.main()
