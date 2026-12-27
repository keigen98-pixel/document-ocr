import os
import tempfile
import unittest

from PIL import Image

import image_convert as ic
from pdf_common import InvalidInputError

SAVE_AS = {"JPG": "JPEG", "WebP": "WEBP", "HEIC": "HEIF"}


class ImageConvertTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp_dir.cleanup)

    def path(self, name):
        return os.path.join(self.temp_dir.name, name)

    def convert(self, name, target):
        src = self.path(name)
        return ic.convert_image(src, ic.default_output_path(src, target), target)

    def test_every_source_to_every_target(self):
        for source, exts in ic.SOURCE_TYPES.items():
            for ext in exts:
                name = f"dari_{ext[1:]}{ext}"
                Image.new("RGB", (64, 48), (200, 30, 30)).save(
                    self.path(name), SAVE_AS.get(source, source))
                for target, (fmt, out_ext, _) in ic.TARGETS.items():
                    with self.subTest(source=ext, target=target):
                        result = self.convert(name, target)
                        if source == target:
                            self.assertIsNone(result["output"])
                            continue
                        self.assertTrue(result["output"].endswith(out_ext))
                        with Image.open(result["output"]) as img:
                            self.assertEqual((img.format, img.size), (fmt, (64, 48)))
                            r, g, _ = img.convert("RGB").getpixel((30, 20))
                            self.assertGreater(r - g, 140)
                        os.remove(result["output"])

    def test_exif_kept_and_rotation_applied(self):
        exif = Image.Exif()
        exif[0x0112] = 6
        exif.get_ifd(0x8769)[0x9003] = "2026:01:02 03:04:05"  # tanggal foto
        for name, fmt in (("a.jpg", "JPEG"), ("b.heic", "HEIF"), ("c.tif", "TIFF")):
            Image.new("RGB", (400, 200), "red").save(self.path(name), fmt,
                                                     exif=exif.tobytes())
            for target in ("JPG", "PNG", "WebP", "HEIC", "TIFF"):
                with self.subTest(source=name, target=target):
                    result = self.convert(name, target)
                    if result["output"] is None:
                        continue
                    with Image.open(result["output"]) as img:
                        self.assertEqual(img.size, (200, 400))
                        self.assertIn(img.getexif().get(0x0112), (None, 1))
                        self.assertEqual(img.getexif().get_ifd(0x8769).get(0x9003),
                                         "2026:01:02 03:04:05")
                    os.remove(result["output"])

    def test_transparency_white_in_jpg_kept_in_webp(self):
        Image.new("RGBA", (50, 50), (0, 0, 0, 0)).save(self.path("logo.png"))
        with Image.open(self.convert("logo.png", "JPG")["output"]) as img:
            self.assertEqual(img.getpixel((5, 5)), (255, 255, 255))
        with Image.open(self.convert("logo.png", "WebP")["output"]) as img:
            self.assertEqual(img.convert("RGBA").getpixel((5, 5))[3], 0)

    def test_16bit_scan_scaled_not_clipped(self):
        Image.new("I;16", (50, 50), 32768).save(self.path("scan.tif"))
        with Image.open(self.convert("scan.tif", "JPG")["output"]) as img:
            self.assertAlmostEqual(img.getpixel((5, 5)), 128, delta=2)

    def test_cmyk_to_png(self):
        Image.new("CMYK", (50, 50), (0, 255, 255, 0)).save(self.path("cetak.jpg"))
        with Image.open(self.convert("cetak.jpg", "PNG")["output"]) as img:
            r, g, _ = img.getpixel((5, 5))
            self.assertGreater(r - g, 150)

    def test_multipage_rejected_and_untouched_on_overwrite(self):
        src = self.path("scan.tif")
        Image.new("L", (50, 50)).save(src, save_all=True,
                                      append_images=[Image.new("L", (50, 50), 255)])
        with self.assertRaisesRegex(InvalidInputError, "2 halaman"):
            ic.convert_image(src, src, "JPG")
        self.assertEqual(os.listdir(self.temp_dir.name), ["scan.tif"])

    def test_overwrite_replaces_original_without_touching_others(self):
        src = self.path("foto.heic")
        Image.new("RGB", (64, 48), "red").save(src, "HEIF")
        with open(self.path("foto.jpg"), "wb") as f:
            f.write(b"foto lain")

        result = ic.convert_image(src, src, "JPG")

        self.assertEqual(result["output"], self.path("foto (2).jpg"))
        self.assertEqual(sorted(os.listdir(self.temp_dir.name)),
                         ["foto (2).jpg", "foto.jpg"])
        self.assertEqual(os.path.getsize(self.path("foto.jpg")), 9)

    def test_overwrite_wrong_extension_fixed_in_place(self):
        src = self.path("salah.jpg")
        Image.new("RGB", (64, 48), "red").save(src, "HEIF")
        self.assertEqual(ic.convert_image(src, src, "JPG")["output"], src)
        with Image.open(src) as img:
            self.assertEqual(img.format, "JPEG")

    def test_too_large_for_webp_keeps_original(self):
        src = self.path("panjang.png")
        Image.new("L", (17000, 2)).save(src)
        with self.assertRaisesRegex(InvalidInputError, "WebP"):
            ic.convert_image(src, src, "WebP")
        self.assertEqual(os.listdir(self.temp_dir.name), ["panjang.png"])


if __name__ == "__main__":
    unittest.main()
