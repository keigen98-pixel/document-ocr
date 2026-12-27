import os
import queue
import tempfile
import tkinter as tk
import unittest
from unittest import mock

from PIL import Image

import pdf_tools_app


class ConvertTabTests(unittest.TestCase):
    def test_folder_with_selected_type_to_other_folder(self):
        with tempfile.TemporaryDirectory() as d:
            src, out = os.path.join(d, "sumber"), os.path.join(d, "hasil")
            os.makedirs(os.path.join(src, "A"))
            img = Image.new("RGB", (40, 30), "red")
            img.save(os.path.join(src, "A", "foto.heic"), "HEIF")
            img.save(os.path.join(src, "A", "lain.png"))
            root = tk.Tk()
            root.withdraw()
            self.addCleanup(root.destroy)
            tab = pdf_tools_app.ConvertTab(root)
            for key, var in tab.types.items():
                var.set(key == "HEIC")

            with mock.patch.object(pdf_tools_app.filedialog, "askdirectory",
                                   return_value=src):
                tab.add_folder()
            tab._run_jobs(tab.make_jobs(list(tab.files)), out, tab.collect_options())

            events = []
            while True:
                try:
                    events.append(tab.events.get_nowait())
                except queue.Empty:
                    break
            self.assertEqual(events[-1], ("done", 1, 0, 0, False))
            self.assertEqual(os.listdir(os.path.join(out, "A")), ["foto.jpg"])


if __name__ == "__main__":
    unittest.main()
