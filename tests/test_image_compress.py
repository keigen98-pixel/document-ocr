import os
import random
import tempfile
import unittest

from PIL import Image, ImageCms

import image_compress
import pdf_common


class ImageCompressTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp_dir.cleanup)

    def path(self, name):
        return os.path.join(self.temp_dir.name, name)

    def make_photo(self, name, size=(3000, 2000), mode="RGB", **save):
        rnd = random.Random(1)
        img = Image.new(mode, size)
        # Noise bertekstur agar file besar dan bisa dikompres.
        small = Image.frombytes(mode, (300, 200),
                                bytes(rnd.randrange(256) for _ in range(
                                    300 * 200 * len(mode))))
        img.paste(small.resize(size))
        img.save(self.path(name), **save)
        return self.path(name)

    def leftovers(self):
        return [n for n in os.listdir(self.temp_dir.name)
                if n.startswith(pdf_common.TEMP_PREFIX)]

    def test_jpeg_compressed_and_resized_to_new_file(self):
        src = self.make_photo("foto.jpg", quality=98)
        out = image_compress.default_output_path(src)
        self.assertEqual(os.path.basename(out), "foto_kompres.jpg")

        result = image_compress.compress_image(src, out, "high")

        self.assertEqual(result["output"], out)
        self.assertLess(result["compressed"], result["original"])
        self.assertEqual(os.path.getsize(out), result["compressed"])
        with Image.open(out) as img:
            self.assertEqual((img.format, max(img.size)), ("JPEG", 1600))
        self.assertTrue(os.path.exists(src))
        self.assertEqual(self.leftovers(), [])

    def test_overwrite_replaces_original_in_place(self):
        src = self.make_photo("foto.jpg", quality=98)
        before = os.path.getsize(src)

        result = image_compress.compress_image(src, src, "medium")

        self.assertEqual(result["output"], src)
        self.assertLess(os.path.getsize(src), before)
        self.assertEqual(os.listdir(self.temp_dir.name), ["foto.jpg"])

    def test_mpo_photo_saved_as_plain_jpeg(self):
        src = self.path("kamera.jpg")
        main = Image.open(self.make_photo("utama.jpg", quality=98))
        main.save(src, "MPO", save_all=True,
                  append_images=[Image.new("RGB", (300, 200), "blue")])
        with Image.open(src) as img:
            self.assertEqual(img.format, "MPO")

        result = image_compress.compress_image(src, src, "high")

        self.assertEqual(result["output"], src)
        with Image.open(src) as img:
            self.assertEqual((img.format, max(img.size)), ("JPEG", 1600))
        main.close()

    def test_not_smaller_leaves_file_untouched(self):
        src = self.path("kecil.jpg")
        Image.new("RGB", (50, 50), "white").save(src, quality=20, optimize=True,
                                                    progressive=True)
        data = open(src, "rb").read()

        result = image_compress.compress_image(src, src, "low")

        self.assertIsNone(result["output"])
        self.assertEqual(open(src, "rb").read(), data)

    def test_png_keeps_transparency_and_format(self):
        src = self.make_photo("logo.png", size=(2000, 2000), mode="RGBA")
        out = self.path("hasil.png")

        result = image_compress.compress_image(src, out, "high")

        self.assertIsNotNone(result["output"])
        with Image.open(out) as img:
            self.assertEqual((img.format, img.mode, img.size), ("PNG", "RGBA", (1600, 1600)))

    def test_heic_stays_heic_upright_and_drops_gps(self):
        src = self.path("IMG_0001.HEIC")
        exif = Image.Exif()
        exif[0x0112] = 6  # putar 90° saat ditampilkan
        exif.get_ifd(0x8825)[1] = "S"  # lokasi GPS
        icc = ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes()
        with Image.open(self.make_photo("asal.png")) as img:
            img.paste("red", (0, 0, 1500, 2000))  # kiri merah → atas setelah diputar
            img.save(src, "HEIF", quality=80, exif=exif.tobytes(), icc_profile=icc)
        with Image.open(src) as img:
            self.assertTrue(img.getexif().get_ifd(0x8825))
        out = image_compress.default_output_path(src)

        result = image_compress.compress_image(src, out, "high")

        self.assertEqual(result["output"], self.path("IMG_0001_kompres.HEIC"))
        self.assertLess(result["compressed"], result["original"])
        with Image.open(out) as img:
            self.assertEqual((img.format, img.size), ("HEIF", (1067, 1600)))
            self.assertFalse(img.getexif().get_ifd(0x8825))
            self.assertEqual(img.info["icc_profile"], icc)
            r, g, _ = img.convert("RGB").getpixel((500, 300))
            self.assertGreater(r - g, 200)

    def test_truncated_heic_rejected(self):
        src = self.path("rusak.heic")
        with Image.open(self.make_photo("asal.png", size=(600, 400))) as img:
            img.save(src, "HEIF")
        with open(src, "rb") as f:
            data = f.read()
        for size in (len(data) // 2, 100):
            with open(src, "wb") as f:
                f.write(data[:size])
            with self.assertRaises(pdf_common.InvalidInputError):
                image_compress.compress_image(src, src, "high")
            self.assertEqual(os.path.getsize(src), size)

    def test_exif_orientation_applied(self):
        src = self.path("hp.jpg")
        exif = Image.Exif()
        exif[0x0112] = 6  # putar 90° saat ditampilkan
        Image.new("RGB", (400, 200), "red").save(src, quality=100, exif=exif)

        image_compress.compress_image(src, src, "low")

        with Image.open(src) as img:
            self.assertEqual(img.size, (200, 400))
            self.assertNotIn(0x0112, img.getexif())

    def test_find_files_scans_subfolders_and_filters(self):
        os.makedirs(self.path("sub"))
        for name in ("b.JPG", "a.png", "catatan.txt", "sub/c.webp", "sub/d.HEIC",
                     pdf_common.TEMP_PREFIX + "x.jpg"):
            open(self.path(name), "wb").close()

        found = pdf_common.find_files(self.temp_dir.name, image_compress.SUPPORTED_EXTS)

        rel = [os.path.relpath(p, self.temp_dir.name) for p in found]
        self.assertEqual(rel, ["a.png", "b.JPG", os.path.join("sub", "c.webp"),
                               os.path.join("sub", "d.HEIC")])

    def test_invalid_file_rejected(self):
        bad = self.path("rusak.jpg")
        with open(bad, "wb") as f:
            f.write(b"bukan gambar")
        with self.assertRaises(pdf_common.InvalidInputError):
            image_compress.compress_image(bad, self.path("x.jpg"))
        with self.assertRaises(pdf_common.MissingFileError):
            image_compress.compress_image(self.path("tidak_ada.jpg"), self.path("x.jpg"))


if __name__ == "__main__":
    unittest.main()
