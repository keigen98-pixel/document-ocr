import os
import tempfile
import unittest
from unittest.mock import patch

import pymupdf

import ocr_engine


class OCREngineTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp_dir.cleanup)

    def path(self, name):
        return os.path.join(self.temp_dir.name, name)

    def make_text_pdf(self, path):
        doc = pymupdf.open()
        page = doc.new_page()
        page.insert_text((72, 100), "OCR TEST 12345", fontsize=30)
        doc.set_metadata({"title": "Test document"})
        doc.save(path)
        doc.close()

    def test_default_output_path_supports_custom_folder(self):
        self.assertEqual(
            ocr_engine.default_output_path(r"C:\input\report.pdf"),
            os.path.join(r"C:\input", "report_OCR.pdf"))
        self.assertEqual(
            ocr_engine.default_output_path("report.png", self.temp_dir.name),
            self.path("report_OCR.pdf"))

    def test_available_languages_ignores_osd(self):
        with tempfile.TemporaryDirectory() as data_dir:
            for name in ("eng.traineddata", "ind.traineddata", "osd.traineddata"):
                open(os.path.join(data_dir, name), "wb").close()
            with patch.object(ocr_engine, "tessdata_dir", return_value=data_dir):
                self.assertEqual(ocr_engine.available_languages(), ["eng", "ind"])

    def test_text_pages_are_copied_and_reported_as_skipped(self):
        input_path = self.path("source.pdf")
        output_path = self.path("result.pdf")
        self.make_text_pdf(input_path)
        progress = []

        result = ocr_engine.ocr_pdf(
            input_path, output_path, languages=("eng",),
            progress_cb=lambda *args: progress.append(args))

        self.assertEqual(result["pages"], 1)
        self.assertEqual(result["skipped"], 1)
        self.assertEqual(progress[0][:2], (1, 1))
        self.assertIn("dilewati", progress[0][2])
        with pymupdf.open(output_path) as result_doc:
            self.assertIn("OCR TEST 12345", result_doc[0].get_text())
            self.assertEqual(result_doc.metadata["title"], "Test document")
            self.assertEqual(result_doc.metadata["producer"], "File-Tools Portable")

    @unittest.skipUnless(
        os.path.isfile(os.path.join(ocr_engine.tessdata_dir(), "eng.traineddata")),
        "English Tesseract data is unavailable")
    def test_image_input_produces_searchable_pdf(self):
        source_pdf = self.path("source.pdf")
        image_path = self.path("scan.png")
        output_path = self.path("searchable.pdf")
        self.make_text_pdf(source_pdf)
        with pymupdf.open(source_pdf) as source:
            source[0].get_pixmap(dpi=200).save(image_path)

        result = ocr_engine.ocr_pdf(
            image_path, output_path, languages=("eng",), dpi=200)

        self.assertEqual(result["pages"], 1)
        self.assertEqual(result["skipped"], 0)
        with pymupdf.open(output_path) as searchable:
            self.assertIn("OCR TEST 12345", searchable[0].get_text().upper())

    def test_cancellation_does_not_replace_existing_output(self):
        input_path = self.path("source.pdf")
        output_path = self.path("result.pdf")
        self.make_text_pdf(input_path)
        with open(output_path, "wb") as output:
            output.write(b"existing result")

        with self.assertRaises(ocr_engine.OCRCancelled):
            ocr_engine.ocr_pdf(
                input_path, output_path, languages=("eng",),
                is_cancelled=lambda: True)

        with open(output_path, "rb") as output:
            self.assertEqual(output.read(), b"existing result")
        self.assertEqual(
            [name for name in os.listdir(self.temp_dir.name)
             if name.startswith(ocr_engine.TEMP_PREFIX)],
            [])

    def test_failed_atomic_replace_preserves_existing_output(self):
        input_path = self.path("source.pdf")
        output_path = self.path("result.pdf")
        self.make_text_pdf(input_path)
        with open(output_path, "wb") as output:
            output.write(b"existing result")

        with patch.object(ocr_engine.os, "replace", side_effect=OSError("replace failed")):
            with self.assertRaisesRegex(OSError, "replace failed"):
                ocr_engine.ocr_pdf(
                    input_path, output_path, languages=("eng",))

        with open(output_path, "rb") as output:
            self.assertEqual(output.read(), b"existing result")
        self.assertFalse(any(
            name.startswith(ocr_engine.TEMP_PREFIX) for name in os.listdir(self.temp_dir.name)))

    def test_rejects_source_as_output(self):
        input_path = self.path("source.pdf")
        self.make_text_pdf(input_path)

        with self.assertRaisesRegex(ValueError, "tidak boleh sama"):
            ocr_engine.ocr_pdf(input_path, input_path, languages=("eng",))

    def test_rejects_non_positive_dpi(self):
        with self.assertRaisesRegex(ValueError, "DPI"):
            ocr_engine.ocr_pdf("missing.pdf", "output.pdf", dpi=0)

    def make_scan_pdf(self, path, image_rotate=0):
        """PDF berisi gambar teks tanpa layer teks; image_rotate meniru scan miring."""
        text = pymupdf.open()
        page = text.new_page()
        page.insert_text((72, 100), "Laporan pemeriksaan pompa dan kompresor",
                         fontsize=18)
        page.insert_text((72, 140), "Kondisi peralatan dalam keadaan baik untuk",
                         fontsize=18)
        page.insert_text((72, 180), "operasi sesuai dengan hasil inspeksi.", fontsize=18)
        pix = page.get_pixmap(dpi=150)
        scan = pymupdf.open()
        w, h = page.rect.width, page.rect.height
        if image_rotate in (90, 270):
            w, h = h, w
        scan_page = scan.new_page(width=w, height=h)
        scan_page.insert_image(scan_page.rect, pixmap=pix, rotate=image_rotate)
        scan.save(path)

    @unittest.skipUnless(
        os.path.isfile(os.path.join(ocr_engine.tessdata_dir(), "ind.traineddata")),
        "Indonesian Tesseract data is unavailable")
    def test_auto_rotate_fixes_sideways_and_upside_down_scans(self):
        for image_rotate in (0, 90, 180, 270):
            with self.subTest(image_rotate=image_rotate):
                input_path = self.path(f"scan_{image_rotate}.pdf")
                output_path = self.path(f"scan_{image_rotate}_OCR.pdf")
                self.make_scan_pdf(input_path, image_rotate)

                result = ocr_engine.ocr_pdf(input_path, output_path)

                self.assertEqual(result["rotated"], 0 if image_rotate == 0 else 1)
                with pymupdf.open(output_path) as doc:
                    text = doc[0].get_text()
                    self.assertIn("pompa", text)
                    self.assertLess(doc[0].rect.width, doc[0].rect.height)

    @unittest.skipUnless(
        os.path.isfile(os.path.join(ocr_engine.tessdata_dir(), "ind.traineddata")),
        "Indonesian Tesseract data is unavailable")
    def test_auto_rotate_can_be_disabled(self):
        input_path = self.path("scan.pdf")
        self.make_scan_pdf(input_path, 180)

        result = ocr_engine.ocr_pdf(
            input_path, self.path("out.pdf"), auto_rotate=False)

        self.assertEqual(result["rotated"], 0)

    def test_corrupt_file_has_friendly_message(self):
        input_path = self.path("bad.pdf")
        with open(input_path, "wb") as f:
            f.write(b"bukan pdf")

        with self.assertRaises(ocr_engine.InvalidInputError) as ctx:
            ocr_engine.ocr_pdf(input_path, self.path("out.pdf"), languages=("eng",))

        self.assertIn("rusak", ocr_engine.describe_error(ctx.exception))

    def test_missing_input_has_friendly_message(self):
        with self.assertRaises(ocr_engine.MissingFileError) as ctx:
            ocr_engine.ocr_pdf(
                self.path("tidak_ada.pdf"), self.path("out.pdf"), languages=("eng",))

        self.assertIn("tidak ditemukan", ocr_engine.describe_error(ctx.exception))

    def test_describe_error_translates_system_errors(self):
        self.assertIn("dibuka program lain",
                      ocr_engine.describe_error(PermissionError("denied")))
        self.assertIn("Memori", ocr_engine.describe_error(MemoryError()))
        self.assertIn("tak terduga", ocr_engine.describe_error(KeyError("x")))

    def test_rejects_missing_language_data(self):
        with tempfile.TemporaryDirectory() as data_dir:
            with patch.object(ocr_engine, "tessdata_dir", return_value=data_dir):
                with self.assertRaises(FileNotFoundError):
                    ocr_engine.ocr_pdf(
                        "missing.pdf", "output.pdf", languages=("eng",))


if __name__ == "__main__":
    unittest.main()
