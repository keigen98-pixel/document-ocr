import os
import queue
import random
import tempfile
import tkinter as tk
import unittest

from PIL import Image

import pdf_tools_app


class MinSizeSkipTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp_dir.cleanup)
        self.root = tk.Tk()
        self.root.withdraw()
        self.addCleanup(self.root.destroy)

    def path(self, name):
        return os.path.join(self.temp_dir.name, name)

    def test_files_below_minimum_are_skipped_untouched(self):
        small = self.path("kecil.jpg")
        Image.new("RGB", (50, 50), "white").save(small, quality=100)
        big = self.path("besar.jpg")
        rnd = random.Random(1)
        noise = Image.frombytes("RGB", (300, 200),
                                bytes(rnd.randrange(256) for _ in range(300 * 200 * 3)))
        noise.resize((3000, 2000)).save(big, quality=98)
        small_data = open(small, "rb").read()
        tab = pdf_tools_app.ImageTab(self.root)

        tab._run_jobs([small, big], None, {"level": "high"}, overwrite=True,
                      min_bytes=100 * 1024)

        events = []
        while True:
            try:
                events.append(tab.events.get_nowait())
            except queue.Empty:
                break
        self.assertEqual(events[-1], ("done", 1, 0, 1, False))
        self.assertIn("dilewati", [e for e in events if e[0] == "log"][0][1])
        self.assertEqual(open(small, "rb").read(), small_data)

    def test_custom_out_dir_keeps_subfolders(self):
        src, out = self.path("sumber"), self.path("hasil")
        rnd = random.Random(1)
        noise = Image.frombytes("RGB", (300, 200),
                                bytes(rnd.randrange(256) for _ in range(300 * 200 * 3)))
        for sub in ("A", "B"):
            os.makedirs(os.path.join(src, sub))
            noise.resize((3000, 2000)).save(os.path.join(src, sub, "foto.jpg"), quality=98)
        tab = pdf_tools_app.ImageTab(self.root)
        found = pdf_tools_app.find_files(src, tab.supported_exts)
        tab.add_paths(found)
        tab.roots.update({os.path.normpath(p): src for p in found})

        tab._run_jobs(list(tab.files), out, {"level": "high"})

        for sub in ("A", "B"):
            self.assertTrue(os.path.isfile(os.path.join(out, sub, "foto_kompres.jpg")))


if __name__ == "__main__":
    unittest.main()
