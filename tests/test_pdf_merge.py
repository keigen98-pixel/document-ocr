import os
import tempfile
import unittest

import pymupdf

import pdf_common
import pdf_merge


class MergeTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp_dir.cleanup)

    def path(self, name):
        return os.path.join(self.temp_dir.name, name)

    def make_pdf(self, name, texts):
        doc = pymupdf.open()
        for t in texts:
            doc.new_page().insert_text((72, 100), t, fontsize=20)
        doc.save(self.path(name))
        doc.close()
        return self.path(name)

    def leftovers(self):
        return [n for n in os.listdir(self.temp_dir.name)
                if n.startswith(pdf_common.TEMP_PREFIX)]

    def test_merges_pdfs_and_images_in_list_order(self):
        a = self.make_pdf("a.pdf", ["A1", "A2"])
        b = self.make_pdf("b.pdf", ["B1"])
        image = self.path("c.png")
        with pymupdf.open(b) as doc:
            doc[0].get_pixmap(dpi=50).save(image)
        progress = []

        result = pdf_merge.merge_pdfs([b, a, image], self.path("out.pdf"),
                                      progress_cb=lambda *args: progress.append(args))

        self.assertEqual(result, {"files": 3, "pages": 4, "output": self.path("out.pdf")})
        with pymupdf.open(self.path("out.pdf")) as doc:
            texts = [p.get_text().strip() for p in doc]
        self.assertEqual(texts[:3], ["B1", "A1", "A2"])
        self.assertEqual(progress[-1][:2], (3, 3))

    def test_needs_at_least_two_files(self):
        a = self.make_pdf("a.pdf", ["A1"])
        with self.assertRaisesRegex(ValueError, "minimal 2"):
            pdf_merge.merge_pdfs([a], self.path("out.pdf"))

    def test_rejects_output_equal_to_an_input(self):
        a = self.make_pdf("a.pdf", ["A1"])
        b = self.make_pdf("b.pdf", ["B1"])
        with self.assertRaisesRegex(ValueError, "tidak boleh sama"):
            pdf_merge.merge_pdfs([a, b], b)

    def test_corrupt_file_is_named_and_nothing_is_written(self):
        a = self.make_pdf("a.pdf", ["A1"])
        with open(self.path("rusak.pdf"), "wb") as f:
            f.write(b"bukan pdf")

        with self.assertRaisesRegex(pdf_common.InvalidInputError, "rusak.pdf: File rusak"):
            pdf_merge.merge_pdfs([a, self.path("rusak.pdf")], self.path("out.pdf"))
        self.assertFalse(os.path.exists(self.path("out.pdf")))
        self.assertEqual(self.leftovers(), [])

    def test_cancel_leaves_no_output(self):
        a = self.make_pdf("a.pdf", ["A1"])
        b = self.make_pdf("b.pdf", ["B1"])
        with self.assertRaises(pdf_common.OperationCancelled):
            pdf_merge.merge_pdfs([a, b], self.path("out.pdf"), is_cancelled=lambda: True)
        self.assertFalse(os.path.exists(self.path("out.pdf")))

    def test_default_output_path(self):
        self.assertEqual(pdf_merge.default_output_path(self.path("a.pdf")),
                         self.path("a_gabungan.pdf"))


if __name__ == "__main__":
    unittest.main()
