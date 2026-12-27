import os
import random
import tempfile
import unittest

import pymupdf

import pdf_common
import pdf_compress

IMAGE_W, IMAGE_H = 900, 675           # ditempatkan di 216 x 162 pt → 300 DPI
IMAGE_RECT = pymupdf.Rect(72, 120, 288, 282)


class CompressTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp_dir.cleanup)

    def path(self, name):
        return os.path.join(self.temp_dir.name, name)

    def make_photo_pdf(self, path, pages=2, noise=True):
        """PDF berisi teks + gambar 300 DPI: 'foto' noise (sulit dikompres
        lossless) atau gradien halus seperti hasil scan (mudah dikompres)."""
        rng = random.Random(0)
        size = IMAGE_W * IMAGE_H * 3
        doc = pymupdf.open()
        for i in range(pages):
            page = doc.new_page()
            page.insert_text((72, 90), f"Foto inspeksi pompa halaman {i + 1}",
                             fontsize=16)
            samples = (rng.randbytes(size) if noise
                       else bytes((n // 300) % 256 for n in range(size)))
            pix = pymupdf.Pixmap(pymupdf.csRGB, IMAGE_W, IMAGE_H, samples, False)
            page.insert_image(IMAGE_RECT, pixmap=pix)
        doc.save(path)
        doc.close()

    def leftovers(self):
        return [n for n in os.listdir(self.temp_dir.name)
                if n.startswith(pdf_common.TEMP_PREFIX)]

    def image_width(self, path):
        with pymupdf.open(path) as doc:
            return doc[0].get_image_info()[0]["width"]

    def test_medium_and_high_shrink_images_and_keep_text(self):
        source = self.path("foto.pdf")
        self.make_photo_pdf(source)
        sizes = {}
        for level, expected_width in (("medium", IMAGE_W // 2),
                                      ("high", IMAGE_W * 96 // 300)):
            with self.subTest(level=level):
                output = self.path(f"foto_{level}.pdf")
                progress = []

                result = pdf_compress.compress_pdf(
                    source, output, level,
                    progress_cb=lambda *args: progress.append(args))

                self.assertEqual(result["output"], output)
                self.assertLess(result["compressed"], result["original"])
                self.assertEqual(os.path.getsize(output), result["compressed"])
                self.assertAlmostEqual(self.image_width(output), expected_width,
                                       delta=2)
                self.assertEqual(progress[-1][0], progress[-1][1])
                with pymupdf.open(output) as doc:
                    self.assertEqual(doc.page_count, 2)
                    self.assertIn("Foto inspeksi pompa", doc[1].get_text())
                sizes[level] = result["compressed"]
        self.assertLess(sizes["high"], sizes["medium"])

    def test_low_keeps_images_untouched(self):
        source = self.path("scan.pdf")
        self.make_photo_pdf(source, noise=False)
        with pymupdf.open(source) as doc:  # versi boros: semua stream tanpa kompresi
            doc.save(self.path("boros.pdf"), expand=255)

        result = pdf_compress.compress_pdf(
            self.path("boros.pdf"), self.path("low.pdf"), "low")

        self.assertEqual(result["output"], self.path("low.pdf"))
        self.assertEqual(self.image_width(self.path("low.pdf")), IMAGE_W)

    def test_already_optimal_pdf_is_not_saved(self):
        source = self.path("foto.pdf")
        self.make_photo_pdf(source)
        first = pdf_compress.compress_pdf(source, self.path("sekali.pdf"), "high")

        second = pdf_compress.compress_pdf(
            first["output"], self.path("dua_kali.pdf"), "low")

        self.assertIsNone(second["output"])
        self.assertFalse(os.path.exists(self.path("dua_kali.pdf")))
        self.assertEqual(self.leftovers(), [])

    def test_overwrite_replaces_original_in_place(self):
        source = self.path("foto.pdf")
        self.make_photo_pdf(source)
        before = os.path.getsize(source)

        result = pdf_compress.compress_pdf(source, source, "high")

        self.assertEqual(result["output"], source)
        self.assertLess(os.path.getsize(source), before)
        with pymupdf.open(source) as doc:
            self.assertEqual(doc.page_count, 2)
        self.assertEqual(os.listdir(self.temp_dir.name), ["foto.pdf"])

    def test_cancel_leaves_no_output(self):
        source = self.path("foto.pdf")
        self.make_photo_pdf(source)
        calls = {"n": 0}

        def cancelled():
            calls["n"] += 1
            return calls["n"] > 1

        with self.assertRaises(pdf_common.OperationCancelled):
            pdf_compress.compress_pdf(source, self.path("out.pdf"), "medium",
                                      is_cancelled=cancelled)
        self.assertFalse(os.path.exists(self.path("out.pdf")))
        self.assertEqual(self.leftovers(), [])

    def test_password_protected_pdf_is_rejected(self):
        source = self.path("foto.pdf")
        self.make_photo_pdf(source, pages=1)
        with pymupdf.open(source) as doc:
            doc.save(self.path("pw.pdf"), encryption=pymupdf.PDF_ENCRYPT_AES_256,
                     user_pw="123", owner_pw="456")

        with self.assertRaisesRegex(pdf_common.InvalidInputError, "password"):
            pdf_compress.compress_pdf(self.path("pw.pdf"), self.path("out.pdf"))

    def test_rejects_invalid_requests(self):
        source = self.path("foto.pdf")
        self.make_photo_pdf(source, pages=1)
        image = self.path("foto.png")
        with open(image, "wb") as f:
            f.write(b"\x89PNG")

        with self.assertRaisesRegex(ValueError, "Hanya file PDF"):
            pdf_compress.compress_pdf(image, self.path("out.pdf"))
        with self.assertRaisesRegex(ValueError, "Level"):
            pdf_compress.compress_pdf(source, self.path("out.pdf"), "ultra")
        with self.assertRaises(pdf_common.MissingFileError):
            pdf_compress.compress_pdf(self.path("tidak_ada.pdf"), self.path("out.pdf"))

    def test_default_output_path(self):
        self.assertEqual(pdf_compress.default_output_path(self.path("a.pdf")),
                         self.path("a_kompres.pdf"))


if __name__ == "__main__":
    unittest.main()
