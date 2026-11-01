"""PDF Tools Portable — GUI Tkinter berbasis tab: OCR dan kompres PDF, offline."""
import ctypes
import os
import queue
import sys
import threading
import time
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

import ocr_engine
import pdf_compress
from pdf_common import OperationCancelled, describe_error, unique_path

APP_TITLE = "PDF Tools Portable"


def format_size(n):
    """Ukuran file gaya Indonesia: 12,4 MB / 830 KB."""
    if n >= 1024 * 1024:
        return f"{n / (1024 * 1024):.1f} MB".replace(".", ",")
    return f"{max(n, 1024) // 1024} KB"


class BatchTab(ttk.Frame):
    """Kerangka tab: daftar file, lokasi hasil, pengaturan, progress, log, worker.
    Subclass mengisi hook: build_options, collect_options, output_path, run_one."""
    file_title = "1. File"
    options_title = "3. Pengaturan"
    supported_exts = {".pdf"}
    output_suffix = ""
    start_text = "Mulai"

    def __init__(self, master):
        super().__init__(master, padding=6)
        self.files = []
        self.events = queue.Queue()
        self.cancel_event = threading.Event()
        self.worker = None
        self.last_output_dir = None
        self._build_ui()
        self.after(100, self._poll_events)

    # ---------- Hook untuk subclass ----------
    def build_options(self, box):
        pass

    def collect_options(self):
        """Validasi pengaturan; kembalikan dict, atau None bila tidak valid."""
        return {}

    def output_path(self, path, out_dir):
        raise NotImplementedError

    def run_one(self, path, output, opts, progress_cb, is_cancelled):
        """Proses satu file; kembalikan keterangan untuk log."""
        raise NotImplementedError

    # ---------- UI ----------
    def _build_ui(self):
        pad = {"padx": 8, "pady": 4}

        files_box = ttk.LabelFrame(self, text=self.file_title)
        files_box.pack(fill="both", expand=True, **pad)
        list_frame = ttk.Frame(files_box)
        list_frame.pack(fill="both", expand=True, padx=6, pady=6)
        self.file_list = tk.Listbox(list_frame, height=5, selectmode="extended")
        scroll = ttk.Scrollbar(list_frame, orient="vertical",
                               command=self.file_list.yview)
        self.file_list.configure(yscrollcommand=scroll.set)
        self.file_list.pack(side="left", fill="both", expand=True)
        scroll.pack(side="right", fill="y")
        btns = ttk.Frame(files_box)
        btns.pack(fill="x", padx=6, pady=(0, 6))
        self.btn_add = ttk.Button(btns, text="Tambah File...", command=self.add_files)
        self.btn_add.pack(side="left")
        self.btn_remove = ttk.Button(btns, text="Hapus Terpilih",
                                     command=self.remove_selected)
        self.btn_remove.pack(side="left", padx=6)
        self.btn_clear = ttk.Button(btns, text="Kosongkan", command=self.clear_files)
        self.btn_clear.pack(side="left")

        out_box = ttk.LabelFrame(self, text="2. Lokasi hasil")
        out_box.pack(fill="x", **pad)
        self.out_mode = tk.StringVar(value="same")
        self.out_dir = tk.StringVar()
        ttk.Radiobutton(
            out_box, text=f"Sama dengan file asli (nama_file{self.output_suffix}.pdf)",
            variable=self.out_mode, value="same").grid(
            row=0, column=0, columnspan=3, sticky="w", padx=6, pady=2)
        ttk.Radiobutton(out_box, text="Folder lain:", variable=self.out_mode,
                        value="custom").grid(row=1, column=0, sticky="w", padx=6, pady=2)
        ttk.Entry(out_box, textvariable=self.out_dir).grid(
            row=1, column=1, sticky="ew", padx=4, pady=2)
        ttk.Button(out_box, text="Pilih...", command=self.choose_out_dir).grid(
            row=1, column=2, padx=6, pady=2)
        out_box.columnconfigure(1, weight=1)

        opt_box = ttk.LabelFrame(self, text=self.options_title)
        opt_box.pack(fill="x", **pad)
        self.build_options(opt_box)

        prog_box = ttk.LabelFrame(self, text="Proses")
        prog_box.pack(fill="both", expand=True, **pad)
        self.status = tk.StringVar(
            value=f"Siap. Tambahkan file lalu klik {self.start_text}.")
        ttk.Label(prog_box, textvariable=self.status).pack(fill="x", padx=6, pady=(6, 2))
        self.step_progress = ttk.Progressbar(prog_box, mode="determinate")
        self.step_progress.pack(fill="x", padx=6, pady=2)
        self.file_progress = ttk.Progressbar(prog_box, mode="determinate")
        self.file_progress.pack(fill="x", padx=6, pady=2)
        self.log = tk.Text(prog_box, height=5, state="disabled", wrap="word")
        self.log.pack(fill="both", expand=True, padx=6, pady=6)

        act = ttk.Frame(self)
        act.pack(fill="x", **pad)
        self.btn_start = ttk.Button(act, text=self.start_text, command=self.start)
        self.btn_start.pack(side="right")
        self.btn_cancel = ttk.Button(act, text="Batal", command=self.cancel,
                                     state="disabled")
        self.btn_cancel.pack(side="right", padx=6)
        self.btn_open_out = ttk.Button(act, text="Buka Folder Hasil",
                                       command=self.open_output_dir, state="disabled")
        self.btn_open_out.pack(side="left")

    # ---------- File ----------
    def add_files(self):
        exts = " ".join(f"*{e}" for e in sorted(self.supported_exts))
        paths = filedialog.askopenfilenames(
            title="Pilih file", parent=self,
            filetypes=[("File yang didukung", exts), ("Semua file", "*.*")])
        self.add_paths(paths)

    def add_paths(self, paths):
        for p in paths:
            p = os.path.normpath(p)
            if p not in self.files:
                self.files.append(p)
                self.file_list.insert("end", p)

    def remove_selected(self):
        for idx in reversed(self.file_list.curselection()):
            self.file_list.delete(idx)
            del self.files[idx]

    def clear_files(self):
        self.file_list.delete(0, "end")
        self.files.clear()

    def choose_out_dir(self):
        d = filedialog.askdirectory(title="Pilih folder hasil", parent=self)
        if d:
            self.out_dir.set(os.path.normpath(d))
            self.out_mode.set("custom")

    # ---------- Run ----------
    def is_running(self):
        return bool(self.worker and self.worker.is_alive())

    def start(self):
        if not self.files:
            messagebox.showwarning(APP_TITLE, "Belum ada file yang dipilih.", parent=self)
            return
        opts = self.collect_options()
        if opts is None:
            return
        out_dir = None
        if self.out_mode.get() == "custom":
            out_dir = self.out_dir.get().strip()
            if not out_dir:
                messagebox.showwarning(APP_TITLE, "Pilih folder hasil terlebih dahulu.",
                                       parent=self)
                return

        self.cancel_event.clear()
        self._set_running(True)
        self._clear_log()
        self.file_progress.configure(maximum=len(self.files), value=0)
        self.step_progress.configure(value=0)
        self.worker = threading.Thread(target=self._run_jobs,
                                       args=(list(self.files), out_dir, opts),
                                       daemon=True)
        self.worker.start()

    def _run_jobs(self, jobs, out_dir, opts):
        ok = failed = 0
        for n, path in enumerate(jobs, 1):
            if self.cancel_event.is_set():
                break
            name = os.path.basename(path)
            self.events.put(("file", n, len(jobs), name))
            output = unique_path(self.output_path(path, out_dir))
            t0 = time.time()
            try:
                detail = self.run_one(
                    path, output, opts,
                    lambda d, t, info: self.events.put(("step", d, t, info)),
                    self.cancel_event.is_set)
                ok += 1
                if os.path.exists(output):
                    self.last_output_dir = os.path.dirname(output)
                self.events.put(("log", f"✔ {name}{detail} "
                                 f"[{time.time() - t0:.0f} detik]"))
            except OperationCancelled:
                self.events.put(("log", f"✖ {name}: dibatalkan"))
                break
            except Exception as e:  # tampilkan error apa pun ke user, lanjut file berikutnya
                failed += 1
                self.events.put(("log", f"✖ {name}: {describe_error(e)}"))
            self.events.put(("filedone", n))
        self.events.put(("done", ok, failed, self.cancel_event.is_set()))

    def _poll_events(self):
        try:
            while True:
                ev = self.events.get_nowait()
                kind = ev[0]
                if kind == "file":
                    _, n, total, name = ev
                    self.status.set(f"File {n}/{total}: {name}")
                    self.step_progress.configure(value=0)
                elif kind == "step":
                    _, done, total, info = ev
                    self.step_progress.configure(maximum=total, value=done)
                    self.status.set(f"{self.status.get().split(' — ')[0]} — {info} "
                                    f"({done}/{total})")
                elif kind == "filedone":
                    self.file_progress.configure(value=ev[1])
                elif kind == "log":
                    self._append_log(ev[1])
                elif kind == "done":
                    _, ok, failed, cancelled = ev
                    self._set_running(False)
                    msg = f"Selesai: {ok} berhasil, {failed} gagal."
                    if cancelled:
                        msg = f"Dibatalkan. {ok} file sudah selesai."
                    self.status.set(msg)
                    self._append_log(msg)
        except queue.Empty:
            pass
        self.after(100, self._poll_events)

    def cancel(self):
        self.cancel_event.set()
        self.status.set("Membatalkan...")

    def open_output_dir(self):
        if self.last_output_dir and os.path.isdir(self.last_output_dir):
            os.startfile(self.last_output_dir)

    # ---------- Helpers ----------
    def _set_running(self, running):
        state = "disabled" if running else "normal"
        for b in (self.btn_start, self.btn_add, self.btn_remove, self.btn_clear):
            b.configure(state=state)
        self.btn_cancel.configure(state="normal" if running else "disabled")
        self.btn_open_out.configure(
            state="normal" if not running and self.last_output_dir else "disabled")

    def _append_log(self, text):
        self.log.configure(state="normal")
        self.log.insert("end", text + "\n")
        self.log.see("end")
        self.log.configure(state="disabled")

    def _clear_log(self):
        self.log.configure(state="normal")
        self.log.delete("1.0", "end")
        self.log.configure(state="disabled")


class OCRTab(BatchTab):
    file_title = "1. File PDF / gambar hasil scan"
    options_title = "3. Pengaturan OCR"
    supported_exts = ocr_engine.SUPPORTED_EXTS
    output_suffix = "_OCR"
    start_text = "Mulai OCR"
    default_langs = {"ind", "eng"}

    def build_options(self, box):
        self.lang_vars = {}
        lang_row = ttk.Frame(box)
        lang_row.pack(fill="x", padx=6, pady=4)
        ttk.Label(lang_row, text="Bahasa:").pack(side="left")
        self.lang_frame = ttk.Frame(lang_row)
        self.lang_frame.pack(side="left", fill="x", expand=True, padx=6)
        ttk.Button(lang_row, text="Tambah bahasa...",
                   command=self.open_tessdata).pack(side="right")
        ttk.Button(lang_row, text="Muat ulang",
                   command=self.refresh_languages).pack(side="right", padx=4)

        misc_row = ttk.Frame(box)
        misc_row.pack(fill="x", padx=6, pady=4)
        ttk.Label(misc_row, text="Kualitas (DPI):").pack(side="left")
        self.dpi = tk.StringVar(value="300")
        ttk.Combobox(misc_row, textvariable=self.dpi, values=("200", "300", "400"),
                     width=6, state="readonly").pack(side="left", padx=6)
        self.skip_text = tk.BooleanVar(value=True)
        ttk.Checkbutton(misc_row, text="Lewati halaman yang sudah berisi teks",
                        variable=self.skip_text).pack(side="left", padx=12)

        rot_row = ttk.Frame(box)
        rot_row.pack(fill="x", padx=6, pady=(0, 4))
        self.auto_rotate = tk.BooleanVar(value=True)
        ttk.Checkbutton(rot_row, text="Putar otomatis halaman yang miring/terbalik",
                        variable=self.auto_rotate).pack(side="left")
        self.refresh_languages()

    def refresh_languages(self):
        previous = {l for l, v in self.lang_vars.items() if v.get()}
        for w in self.lang_frame.winfo_children():
            w.destroy()
        self.lang_vars = {}
        langs = ocr_engine.available_languages()
        if not langs:
            ttk.Label(self.lang_frame, text="(folder tessdata kosong)",
                      foreground="red").pack(side="left")
            return
        selected = (previous & set(langs) or self.default_langs & set(langs)
                    or {langs[0]})
        for i, lang in enumerate(langs):
            var = tk.BooleanVar(value=lang in selected)
            self.lang_vars[lang] = var
            ttk.Checkbutton(self.lang_frame, text=lang, variable=var).grid(
                row=i // 8, column=i % 8, sticky="w", padx=(0, 8))

    def open_tessdata(self):
        folder = ocr_engine.tessdata_dir()
        os.makedirs(folder, exist_ok=True)
        messagebox.showinfo(
            "Tambah bahasa",
            "Salin file <kode>.traineddata ke folder yang akan dibuka,\n"
            "lalu klik 'Muat ulang'.\n\n"
            "File bisa diunduh dari:\n"
            "github.com/tesseract-ocr/tessdata_fast\n\n"
            "Contoh: ara (Arab), chi_sim (Mandarin), jpn (Jepang), "
            "msa (Melayu), jav (Jawa).", parent=self)
        os.startfile(folder)

    def collect_options(self):
        langs = [l for l, v in self.lang_vars.items() if v.get()]
        if not langs:
            messagebox.showwarning(APP_TITLE, "Pilih minimal satu bahasa.", parent=self)
            return None
        return {"languages": langs, "dpi": int(self.dpi.get()),
                "skip_text_pages": self.skip_text.get(),
                "auto_rotate": self.auto_rotate.get()}

    def output_path(self, path, out_dir):
        return ocr_engine.default_output_path(path, out_dir)

    def run_one(self, path, output, opts, progress_cb, is_cancelled):
        result = ocr_engine.ocr_pdf(path, output, progress_cb=progress_cb,
                                    is_cancelled=is_cancelled, **opts)
        rotated = (f", {result['rotated']} diputar otomatis"
                   if result["rotated"] else "")
        return (f" → {os.path.basename(output)} "
                f"({result['pages']} halaman{rotated})")


class CompressTab(BatchTab):
    file_title = "1. File PDF yang akan dikompres"
    options_title = "3. Tingkat kompresi"
    supported_exts = {".pdf"}
    output_suffix = "_kompres"
    start_text = "Mulai Kompres"

    def build_options(self, box):
        self.level = tk.StringVar(value="medium")
        for key, info in pdf_compress.LEVELS.items():
            row = ttk.Frame(box)
            row.pack(fill="x", padx=6, pady=2)
            ttk.Radiobutton(row, text=info["label"], variable=self.level, value=key,
                            width=14).pack(side="left")
            ttk.Label(row, text=info["description"], foreground="#555555").pack(
                side="left", padx=(4, 0))

    def collect_options(self):
        return {"level": self.level.get()}

    def output_path(self, path, out_dir):
        return pdf_compress.default_output_path(path, out_dir)

    def run_one(self, path, output, opts, progress_cb, is_cancelled):
        result = pdf_compress.compress_pdf(path, output, opts["level"],
                                           progress_cb=progress_cb,
                                           is_cancelled=is_cancelled)
        if result["output"] is None:
            return (f": sudah optimal ({format_size(result['original'])}), "
                    "tidak bisa diperkecil lagi — file baru tidak dibuat")
        # Dibulatkan ke bawah: 99,1% tampil 99%, tidak pernah "100%".
        saved = (result["original"] - result["compressed"]) * 100 // result["original"]
        return (f" → {os.path.basename(output)} "
                f"({format_size(result['original'])} → "
                f"{format_size(result['compressed'])}, hemat {saved}%)")


class App:
    def __init__(self, root):
        self.root = root
        root.title(APP_TITLE)
        s = root.winfo_fpixels("1i") / 96  # faktor scaling layar (125% -> 1.25)
        root.geometry(f"{int(780 * s)}x{int(700 * s)}")
        root.minsize(int(660 * s), int(620 * s))
        root.protocol("WM_DELETE_WINDOW", self.on_close)

        notebook = ttk.Notebook(root)
        notebook.pack(fill="both", expand=True, padx=8, pady=8)
        self.ocr_tab = OCRTab(notebook)
        self.compress_tab = CompressTab(notebook)
        notebook.add(self.ocr_tab, text="  OCR (PDF Searchable)  ")
        notebook.add(self.compress_tab, text="  Kompres PDF  ")
        self.tabs = (self.ocr_tab, self.compress_tab)

    def on_close(self):
        running = [t for t in self.tabs if t.is_running()]
        if running:
            if not messagebox.askyesno(APP_TITLE, "Proses masih berjalan. Keluar sekarang?"):
                return
            for t in running:
                t.cancel_event.set()
        self.root.destroy()


def main():
    if sys.platform == "win32":
        try:  # teks tajam di layar dengan scaling >100%
            ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except (AttributeError, OSError):
            pass
    root = tk.Tk()
    try:
        ttk.Style(root).theme_use("vista")
    except tk.TclError:
        pass
    app = App(root)
    # File yang di-drag ke ikon exe / "Send to" masuk ke tab OCR.
    app.ocr_tab.add_paths(p for p in sys.argv[1:] if os.path.isfile(p)
                          and os.path.splitext(p)[1].lower() in ocr_engine.SUPPORTED_EXTS)
    root.mainloop()


if __name__ == "__main__":
    main()
