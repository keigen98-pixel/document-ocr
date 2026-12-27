import csv
import os
import tempfile
import unittest

import duplicate_finder as df
from pdf_common import OperationCancelled


class DuplicateFinderTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp_dir.cleanup)
        self.root = self.temp_dir.name

    def make(self, rel, data):
        p = os.path.normpath(os.path.join(self.root, rel))
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "wb") as f:
            f.write(data)
        return p

    def rel_groups(self, groups):
        return sorted(sorted(os.path.relpath(p, self.root) for p in g) for g in groups)

    def test_hash_finds_identical_content_across_folders(self):
        self.make("A/foto.jpg", b"isi-sama")
        self.make("B/lain.jpg", b"isi-sama")
        self.make("B/beda.jpg", b"isi-beda")  # ukuran sama, isi beda
        self.make("kosong.jpg", b"")  # file 0 byte diabaikan

        groups = df.find_duplicates(df.scan([self.root]))

        self.assertEqual(self.rel_groups(groups),
                         [[os.path.join("A", "foto.jpg"), os.path.join("B", "lain.jpg")]])

    def test_name_with_copy_suffix_and_extension(self):
        self.make("A/foto.jpg", b"1")
        self.make("B/Foto (2).jpg", b"22")
        self.make("C/foto - Copy.jpg", b"333")
        self.make("C/foto.png", b"4444")
        roots = df.scan([self.root])

        plain = df.find_duplicates(roots, by_name=True, by_hash=False)
        loose = df.find_duplicates(roots, by_name=True, by_ext=True, by_hash=False,
                                   ignore_copy_suffix=True)

        self.assertEqual(self.rel_groups(plain),
                         [[os.path.join("A", "foto.jpg"), os.path.join("C", "foto.png")]])
        self.assertEqual(len(loose[0]), 3)
        self.assertNotIn(os.path.join(self.root, "C", "foto.png"), loose[0])

    def test_type_filter(self):
        self.make("a.pdf", b"x")
        self.make("b.pdf", b"x")
        self.make("a.txt", b"x")
        self.assertEqual(len(df.scan([self.root], df.TYPE_FILTERS["PDF"])), 2)

    def test_move_keeps_first_and_logs(self):
        a = self.make("src/A/foto.jpg", b"isi")
        b = self.make("src/B/foto.jpg", b"isi")
        os.utime(a, (1, 1))  # a terlama
        src = os.path.join(self.root, "src")
        roots = df.scan([src])
        groups = [df.order_group(g, "Terlama") for g in df.find_duplicates(roots)]
        dest = os.path.join(self.root, "dup")

        moved, errors = df.move_duplicates(groups, dest, roots)

        self.assertEqual((moved, errors), (1, []))
        self.assertTrue(os.path.exists(a))
        self.assertFalse(os.path.exists(b))
        new = os.path.join(dest, "src", "B", "foto.jpg")
        self.assertTrue(os.path.exists(new))
        with open(os.path.join(dest, "daftar_pindahan.csv"), encoding="utf-8-sig") as f:
            self.assertEqual(list(csv.reader(f))[1], [b, new])

    def test_cancel_during_hash(self):
        self.make("a.bin", b"x")
        self.make("b.bin", b"x")
        with self.assertRaises(OperationCancelled):
            df.find_duplicates(df.scan([self.root]), is_cancelled=lambda: True)


if __name__ == "__main__":
    unittest.main()
