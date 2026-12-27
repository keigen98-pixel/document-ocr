import os
import tempfile
import unittest

from PIL import Image

import kembalikan_hasil


class RestoreTests(unittest.TestCase):
    def test_duplicate_names_matched_by_content(self):
        with tempfile.TemporaryDirectory() as d:
            src, out = os.path.join(d, "sumber"), os.path.join(d, "hasil")
            colors = {"A": "red", "B": "blue"}
            for sub, color in colors.items():
                os.makedirs(os.path.join(src, sub))
                img = Image.new("RGB", (200, 100), color)
                img.paste("white", (0, 0, 100, 50))
                img.save(os.path.join(src, sub, "foto.jpg"))
            os.makedirs(out)
            # Hasil lama tercampur: urutan nama tidak sesuai urutan folder.
            Image.new("RGB", (200, 100), "blue").save(os.path.join(out, "foto_kompres.jpg"))
            Image.new("RGB", (200, 100), "red").save(os.path.join(out, "foto_kompres (2).jpg"))

            kembalikan_hasil.main([src, out, "--jalankan"])

            for sub, color in colors.items():
                with Image.open(os.path.join(out, sub, "foto_kompres.jpg")) as img:
                    r, _, b = img.convert("RGB").getpixel((150, 80))
                    self.assertEqual("red" if r > b else "blue", color)
            self.assertEqual(sorted(os.listdir(out)), ["A", "B"])


if __name__ == "__main__":
    unittest.main()
