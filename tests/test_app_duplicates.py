import os
import tempfile
import tkinter as tk
import unittest

import pdf_tools_app


class DuplicateTabTests(unittest.TestCase):
    def test_search_fills_tree_and_keeps_oldest(self):
        with tempfile.TemporaryDirectory() as d:
            paths = []
            for sub in ("A", "B"):
                os.makedirs(os.path.join(d, sub))
                paths.append(os.path.join(d, sub, "x.txt"))
                with open(paths[-1], "w") as f:
                    f.write("sama")
            os.utime(paths[1], (1, 1))  # B paling lama
            root = tk.Tk()
            root.withdraw()
            self.addCleanup(root.destroy)
            tab = pdf_tools_app.DuplicateTab(root)
            opts = dict(by_name=False, by_ext=False, by_hash=True,
                        ignore_copy_suffix=True)

            tab._run([d], None, opts)
            tab._poll_events()

            group = tab.tree.get_children()
            self.assertEqual(len(group), 1)
            rows = [tab.tree.item(i) for i in tab.tree.get_children(group[0])]
            self.assertEqual((rows[0]["text"], rows[0]["values"][-1]),
                             (paths[1], "disimpan"))
            self.assertEqual(str(tab.btn_move["state"]), "normal")


if __name__ == "__main__":
    unittest.main()
