"""File Tools Portable — GUI Tkinter berbasis tab: PDF, gambar, video, duplikat; offline."""
import ctypes
import os
import queue
import subprocess
import sys
import threading
import time
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

import duplicate_finder
import image_compress
import image_convert
import ocr_engine
import pdf_compress
import pdf_merge
import video_compress
from pdf_common import OperationCancelled, describe_error, find_files, unique_path

APP_TITLE = "File Tools Portable"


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
    output_ext = ".pdf"
    allow_overwrite = False  # tampilkan pilihan "Timpa file asli"
    overwrite_text = "Timpa file asli (file asli diganti hasil kompres)"
    allow_min_size = False  # tampilkan pilihan "Lewati file lebih kecil dari ... KB"
    start_text = "Mulai"

    def __init__(self, master):
        super().__init__(master, padding=6)
        self.files = []
        self.roots = {}  # file dari "Tambah Folder" → folder yang dipilih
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

    def make_jobs(self, files):
        """Daftar pekerjaan; default satu pekerjaan per file."""
        return files

    def job_name(self, job):
        return os.path.basename(job)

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
        btns = self.file_buttons = ttk.Frame(files_box)
        btns.pack(fill="x", padx=6, pady=(0, 6))
        self.btn_add = ttk.Button(btns, text="Tambah File...", command=self.add_files)
        self.btn_add.pack(side="left")
        self.btn_add_dir = ttk.Button(btns, text="Tambah Folder...",
                                      command=self.add_folder)
        self.btn_add_dir.pack(side="left", padx=(6, 0))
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
            out_box, text=f"Sama dengan file asli "
                          f"(nama_file{self.output_suffix}{self.output_ext})",
            variable=self.out_mode, value="same").grid(
            row=0, column=0, columnspan=3, sticky="w", padx=6, pady=2)
        if self.allow_overwrite:
            ttk.Radiobutton(
                out_box, text=self.overwrite_text,
                variable=self.out_mode, value="overwrite").grid(
                row=2, column=0, columnspan=3, sticky="w", padx=6, pady=2)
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
        if self.allow_min_size:
            row = ttk.Frame(opt_box)
            row.pack(fill="x", padx=6, pady=(6, 4))
            self.min_size_on = tk.BooleanVar(value=False)
            self.min_size_kb = tk.StringVar(value="500")
            ttk.Checkbutton(row, text="Lewati file yang lebih kecil dari",
                            variable=self.min_size_on).pack(side="left")
            ttk.Spinbox(row, from_=1, to=10_000_000, increment=100, width=9,
                        textvariable=self.min_size_kb).pack(side="left", padx=4)
            ttk.Label(row, text="KB").pack(side="left")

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

    def add_folder(self):
        folder = filedialog.askdirectory(title="Pilih folder", parent=self)
        if not folder:
            return
        found = find_files(folder, self.supported_exts)
        before = len(self.files)
        self.add_paths(found)
        for p in found:
            self.roots.setdefault(os.path.normpath(p), os.path.normpath(folder))
        exts = ", ".join(sorted(self.supported_exts))
        self.status.set(f"{len(self.files) - before} file baru ditambahkan dari folder "
                        f"(termasuk subfolder)." if found else
                        f"Tidak ada file {exts} di folder itu.")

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
        self.roots.clear()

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
        min_bytes = 0
        if self.allow_min_size and self.min_size_on.get():
            try:
                min_bytes = int(self.min_size_kb.get().strip()) * 1024
            except ValueError:
                min_bytes = 0
            if min_bytes <= 0:
                messagebox.showwarning(APP_TITLE, "Isi batas ukuran minimum dengan angka "
                                       "KB lebih dari 0.", parent=self)
                return
        overwrite = self.out_mode.get() == "overwrite"
        if overwrite and not messagebox.askyesno(
                APP_TITLE, f"{len(self.files)} file asli akan ditimpa dan tidak bisa "
                "dikembalikan. Lanjutkan?", icon="warning", parent=self):
            return

        self.cancel_event.clear()
        self._set_running(True)
        self._clear_log()
        jobs = self.make_jobs(list(self.files))
        self.file_progress.configure(maximum=len(jobs), value=0)
        self.step_progress.configure(value=0)
        self.worker = threading.Thread(target=self._run_jobs,
                                       args=(jobs, out_dir, opts, overwrite, min_bytes),
                                       daemon=True)
        self.worker.start()

    def _run_jobs(self, jobs, out_dir, opts, overwrite=False, min_bytes=0):
        ok = failed = skipped = 0
        for n, path in enumerate(jobs, 1):
            if self.cancel_event.is_set():
                break
            name = self.job_name(path)
            self.events.put(("file", n, len(jobs), name))
            size = os.path.getsize(path) if min_bytes and os.path.isfile(path) else None
            if size is not None and size < min_bytes:
                skipped += 1
                self.events.put(("log", f"– {name}: dilewati ({format_size(size)}, "
                                 f"di bawah batas {format_size(min_bytes)})"))
                self.events.put(("filedone", n))
                continue
            dest = out_dir
            root = self.roots.get(path) if out_dir and isinstance(path, str) else None
            if root:  # pertahankan struktur subfolder di folder hasil
                dest = os.path.normpath(os.path.join(
                    out_dir, os.path.relpath(os.path.dirname(path), root)))
            output = path if overwrite else unique_path(self.output_path(path, dest))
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
        self.events.put(("done", ok, failed, skipped, self.cancel_event.is_set()))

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
                    _, ok, failed, skipped, cancelled = ev
                    self._set_running(False)
                    msg = f"Selesai: {ok} berhasil, {failed} gagal."
                    if skipped:
                        msg = msg[:-1] + f", {skipped} dilewati (terlalu kecil)."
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
        for b in (self.btn_start, self.btn_add, self.btn_add_dir, self.btn_remove,
                  self.btn_clear):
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
    allow_overwrite = True
    allow_min_size = True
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


class MergeTab(BatchTab):
    file_title = "1. File yang akan digabung (urutan = urutan halaman)"
    options_title = "3. Urutan"
    supported_exts = ocr_engine.SUPPORTED_EXTS
    output_suffix = "_gabungan"
    start_text = "Mulai Gabung"

    def __init__(self, master):
        super().__init__(master)
        for text, delta in (("▲ Naik", -1), ("▼ Turun", 1)):
            ttk.Button(self.file_buttons, text=text,
                       command=lambda d=delta: self.move_selected(d)).pack(
                side="left", padx=(6, 0))

    def build_options(self, box):
        ttk.Label(box, foreground="#555555", text=(
            "Halaman disusun sesuai urutan daftar di atas. Pilih satu file lalu klik "
            "▲ Naik / ▼ Turun untuk mengubah urutan.\nNama hasil mengikuti file "
            "pertama: nama_file_gabungan.pdf. PDF dan gambar (JPG/PNG/...) bisa dicampur."
        )).pack(fill="x", padx=6, pady=4)

    def move_selected(self, delta):
        sel = self.file_list.curselection()
        if len(sel) != 1:
            return
        i, j = sel[0], sel[0] + delta
        if not 0 <= j < len(self.files):
            return
        self.files[i], self.files[j] = self.files[j], self.files[i]
        self.file_list.delete(i)
        self.file_list.insert(j, self.files[j])
        self.file_list.selection_set(j)
        self.file_list.see(j)

    def collect_options(self):
        if len(self.files) < 2:
            messagebox.showwarning(APP_TITLE, "Pilih minimal 2 file untuk digabung.",
                                   parent=self)
            return None
        return {}

    def make_jobs(self, files):
        return [files]  # semua file → satu PDF

    def job_name(self, job):
        return f"{len(job)} file"

    def output_path(self, job, out_dir):
        return pdf_merge.default_output_path(job[0], out_dir)

    def run_one(self, job, output, opts, progress_cb, is_cancelled):
        result = pdf_merge.merge_pdfs(job, output, progress_cb=progress_cb,
                                      is_cancelled=is_cancelled)
        return f" → {os.path.basename(output)} ({result['pages']} halaman)"


class ImageTab(BatchTab):
    file_title = "1. Gambar yang akan dikompres (JPG / PNG / WebP / HEIC)"
    options_title = "3. Tingkat kompresi"
    supported_exts = image_compress.SUPPORTED_EXTS
    output_suffix = "_kompres"
    output_ext = ".jpg"
    allow_overwrite = True
    allow_min_size = True
    start_text = "Mulai Kompres"

    def build_options(self, box):
        self.level = tk.StringVar(value="medium")
        for key, info in image_compress.LEVELS.items():
            row = ttk.Frame(box)
            row.pack(fill="x", padx=6, pady=2)
            ttk.Radiobutton(row, text=info["label"], variable=self.level, value=key,
                            width=14).pack(side="left")
            ttk.Label(row, text=info["description"], foreground="#555555").pack(
                side="left", padx=(4, 0))

    def collect_options(self):
        return {"level": self.level.get()}

    def output_path(self, path, out_dir):
        return image_compress.default_output_path(path, out_dir)

    def run_one(self, path, output, opts, progress_cb, is_cancelled):
        result = image_compress.compress_image(path, output, opts["level"])
        if result["output"] is None:
            return (f": sudah optimal ({format_size(result['original'])}), "
                    "file tidak diubah")
        saved = (result["original"] - result["compressed"]) * 100 // result["original"]
        return (f" → {os.path.basename(output)} "
                f"({format_size(result['original'])} → "
                f"{format_size(result['compressed'])}, hemat {saved}%)")


class VideoTab(ImageTab):
    file_title = "1. Video yang akan dikompres (MP4 / MOV / MKV / AVI / ...)"
    supported_exts = video_compress.SUPPORTED_EXTS
    output_ext = ".mp4"

    def build_options(self, box):
        self.level = tk.StringVar(value="medium")
        for key, info in video_compress.LEVELS.items():
            row = ttk.Frame(box)
            row.pack(fill="x", padx=6, pady=2)
            ttk.Radiobutton(row, text=info["label"], variable=self.level, value=key,
                            width=14).pack(side="left")
            ttk.Label(row, text=info["description"], foreground="#555555").pack(
                side="left", padx=(4, 0))
        ttk.Label(box, text="Hasil selalu MP4 (H.264). Video panjang butuh waktu "
                  "beberapa menit.", foreground="#555555").pack(anchor="w", padx=6)

    def output_path(self, path, out_dir):
        return video_compress.default_output_path(path, out_dir)

    def run_one(self, path, output, opts, progress_cb, is_cancelled):
        result = video_compress.compress_video(path, output, opts["level"],
                                               progress_cb, is_cancelled)
        if result["output"] is None:
            return (f": sudah optimal ({format_size(result['original'])}), "
                    "file tidak diubah")
        saved = (result["original"] - result["compressed"]) * 100 // result["original"]
        return (f" → {os.path.basename(result['output'])} "
                f"({format_size(result['original'])} → "
                f"{format_size(result['compressed'])}, hemat {saved}%)")


class ConvertTab(BatchTab):
    file_title = "1. Gambar yang akan diubah formatnya"
    options_title = "3. Ubah ke format"
    output_ext = ".<format baru>"
    allow_overwrite = True
    overwrite_text = "Timpa file asli (file asli diganti format baru)"
    start_text = "Mulai Ubah"

    @property
    def supported_exts(self):
        """Ekstensi dari jenis yang dicentang; dipakai Tambah File dan Tambah Folder."""
        return set().union(*(image_convert.SOURCE_TYPES[k]
                             for k, v in self.types.items() if v.get()))

    def build_options(self, box):
        row = ttk.Frame(self.file_buttons.master)
        row.pack(fill="x", padx=6, pady=(0, 6), before=self.file_buttons)
        ttk.Label(row, text="Deteksi jenis:").pack(side="left")
        self.types = {}
        for key in image_convert.SOURCE_TYPES:
            var = self.types[key] = tk.BooleanVar(value=True)
            # Centang terakhir tidak bisa dilepas: minimal satu jenis harus dicari.
            ttk.Checkbutton(row, text=key, variable=var,
                            command=lambda v=var: self.supported_exts or v.set(True)
                            ).pack(side="left", padx=(6, 0))

        self.target = tk.StringVar(value="JPG")
        row = ttk.Frame(box)
        row.pack(fill="x", padx=6, pady=2)
        for key in image_convert.TARGETS:
            ttk.Radiobutton(row, text=key, variable=self.target, value=key).pack(
                side="left", padx=(0, 14))
        ttk.Label(box, text="Gambar yang sudah berformat itu dilewati. Tanggal foto dan "
                  "lokasi GPS ikut tersimpan (kecuali BMP).",
                  foreground="#555555").pack(anchor="w", padx=6, pady=(0, 4))

    def collect_options(self):
        return {"target": self.target.get()}

    def output_path(self, path, out_dir):
        return image_convert.default_output_path(path, self.job_target, out_dir)

    def make_jobs(self, files):
        self.job_target = self.target.get()  # dibaca worker; Tk var hanya untuk thread UI
        return files

    def run_one(self, path, output, opts, progress_cb, is_cancelled):
        result = image_convert.convert_image(path, output, opts["target"])
        if result["output"] is None:
            return f": sudah berformat {opts['target']}, tidak diubah"
        return (f" → {os.path.basename(result['output'])} "
                f"({format_size(result['original'])} → "
                f"{format_size(result['converted'])})")


class DuplicateTab(ttk.Frame):
    """Cari file duplikat; duplikat dipindah (bukan dihapus) agar bisa dikembalikan."""

    def __init__(self, master):
        super().__init__(master, padding=6)
        self.folders = []
        self.groups = []
        self.roots = {}
        self.events = queue.Queue()
        self.cancel_event = threading.Event()
        self.worker = None
        self._build_ui()
        self.after(100, self._poll_events)

    def _build_ui(self):
        pad = {"padx": 8, "pady": 4}
        box = ttk.LabelFrame(self, text="1. Folder yang dicari (termasuk subfolder)")
        box.pack(fill="x", **pad)
        self.folder_list = tk.Listbox(box, height=3)
        self.folder_list.pack(fill="x", padx=6, pady=6)
        btns = ttk.Frame(box)
        btns.pack(fill="x", padx=6, pady=(0, 6))
        self.btn_add = ttk.Button(btns, text="Tambah Folder...", command=self.add_folder)
        self.btn_add.pack(side="left")
        self.btn_clear = ttk.Button(btns, text="Kosongkan", command=self.clear_folders)
        self.btn_clear.pack(side="left", padx=6)

        box = ttk.LabelFrame(self, text="2. Dianggap duplikat bila sama...")
        box.pack(fill="x", **pad)
        self.by_hash = tk.BooleanVar(value=True)
        self.by_name = tk.BooleanVar(value=False)
        self.by_ext = tk.BooleanVar(value=False)
        self.ignore_copy = tk.BooleanVar(value=True)
        row = ttk.Frame(box)
        row.pack(fill="x", padx=6, pady=2)
        ttk.Checkbutton(row, text="Isi file (hash, paling akurat)",
                        variable=self.by_hash).pack(side="left")
        ttk.Checkbutton(row, text="Nama file", variable=self.by_name).pack(
            side="left", padx=12)
        ttk.Checkbutton(row, text="Ekstensi / tipe file", variable=self.by_ext).pack(
            side="left")
        ttk.Checkbutton(box, text="Abaikan akhiran salinan pada nama: (2), - Copy, "
                        "- Salinan", variable=self.ignore_copy).pack(
            anchor="w", padx=6, pady=2)
        row = ttk.Frame(box)
        row.pack(fill="x", padx=6, pady=(2, 6))
        ttk.Label(row, text="Jenis file:").pack(side="left")
        self.type_filter = tk.StringVar(value="Semua file")
        ttk.Combobox(row, textvariable=self.type_filter, state="readonly", width=20,
                     values=list(duplicate_finder.TYPE_FILTERS)).pack(side="left", padx=4)
        ttk.Label(row, text="   File yang disimpan:").pack(side="left")
        self.keep_rule = tk.StringVar(value="Terlama")
        keep = ttk.Combobox(row, textvariable=self.keep_rule, state="readonly", width=15,
                            values=list(duplicate_finder.KEEP_RULES))
        keep.pack(side="left", padx=4)
        keep.bind("<<ComboboxSelected>>", lambda e: self._show_groups())
        self.btn_start = ttk.Button(row, text="Cari Duplikat", command=self.start)
        self.btn_start.pack(side="right")
        self.btn_cancel = ttk.Button(row, text="Batal", state="disabled",
                                     command=self.cancel_event.set)
        self.btn_cancel.pack(side="right", padx=6)

        box = ttk.LabelFrame(self, text="3. Hasil (klik dua kali untuk membuka lokasi)")
        box.pack(fill="both", expand=True, **pad)
        self.status = tk.StringVar(value="Tambahkan folder lalu klik Cari Duplikat.")
        ttk.Label(box, textvariable=self.status).pack(fill="x", padx=6, pady=(6, 2))
        self.progress = ttk.Progressbar(box, mode="determinate")
        self.progress.pack(fill="x", padx=6, pady=2)
        frame = ttk.Frame(box)
        frame.pack(fill="both", expand=True, padx=6, pady=6)
        self.tree = ttk.Treeview(frame, columns=("size", "date", "state"), height=8)
        for col, text, width in (("#0", "File", 380), ("size", "Ukuran", 80),
                                 ("date", "Diubah", 120), ("state", "Status", 80)):
            self.tree.heading(col, text=text, anchor="w")
            self.tree.column(col, width=width, stretch=col == "#0")
        scroll = ttk.Scrollbar(frame, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=scroll.set)
        self.tree.pack(side="left", fill="both", expand=True)
        scroll.pack(side="right", fill="y")
        self.tree.bind("<Double-1>", lambda e: self.open_location())

        act = ttk.Frame(self)
        act.pack(fill="x", **pad)
        self.btn_move = ttk.Button(act, text="Pindahkan Duplikat ke Folder...",
                                   command=self.move, state="disabled")
        self.btn_move.pack(side="right")
        self.btn_report = ttk.Button(act, text="Simpan Laporan CSV...",
                                     command=self.save_report, state="disabled")
        self.btn_report.pack(side="right", padx=6)

    def is_running(self):
        return bool(self.worker and self.worker.is_alive())

    def add_folder(self):
        folder = filedialog.askdirectory(title="Pilih folder", parent=self)
        if folder and os.path.normpath(folder) not in self.folders:
            self.folders.append(os.path.normpath(folder))
            self.folder_list.insert("end", self.folders[-1])

    def clear_folders(self):
        self.folders.clear()
        self.folder_list.delete(0, "end")

    def start(self):
        if not self.folders:
            messagebox.showwarning(APP_TITLE, "Tambahkan folder dulu.", parent=self)
            return
        if not (self.by_hash.get() or self.by_name.get()):
            messagebox.showwarning(APP_TITLE, "Centang minimal \"Isi file\" atau "
                                   "\"Nama file\".", parent=self)
            return
        opts = dict(by_name=self.by_name.get(), by_ext=self.by_ext.get(),
                    by_hash=self.by_hash.get(), ignore_copy_suffix=self.ignore_copy.get())
        self.cancel_event.clear()
        self._set_running(True)
        self.groups, self.roots = [], {}
        self._show_groups()
        self.worker = threading.Thread(
            target=self._run, daemon=True,
            args=(list(self.folders),
                  duplicate_finder.TYPE_FILTERS[self.type_filter.get()], opts))
        self.worker.start()

    def _run(self, folders, exts, opts):
        try:
            self.events.put(("status", "Memindai folder..."))
            roots = duplicate_finder.scan(folders, exts)
            self.events.put(("status", f"{len(roots)} file ditemukan, membandingkan..."))
            groups = duplicate_finder.find_duplicates(
                roots, progress_cb=lambda d, t, n: self.events.put(("progress", d, t, n)),
                is_cancelled=self.cancel_event.is_set, **opts)
            self.events.put(("done", groups, roots))
        except OperationCancelled:
            self.events.put(("status", "Dibatalkan."))
        except Exception as e:  # tampilkan error apa pun ke user
            self.events.put(("status", describe_error(e)))
        finally:
            self.events.put(("idle",))

    def _poll_events(self):
        try:
            while True:
                ev = self.events.get_nowait()
                if ev[0] == "status":
                    self.status.set(ev[1])
                elif ev[0] == "progress":
                    _, done, total, name = ev
                    self.progress.configure(maximum=total, value=done)
                    self.status.set(f"Menghitung hash {done}/{total}: {name}")
                elif ev[0] == "done":
                    self.groups, self.roots = ev[1], ev[2]
                    self._show_groups()
                elif ev[0] == "idle":
                    self._set_running(False)
        except queue.Empty:
            pass
        self.after(100, self._poll_events)

    def _show_groups(self):
        """Isi tabel; elemen pertama tiap grup (menurut aturan simpan) = disimpan."""
        self.tree.delete(*self.tree.get_children())
        rule = self.keep_rule.get()
        try:
            self.groups = [duplicate_finder.order_group(g, rule) for g in self.groups]
        except OSError:  # file berubah sejak dicari
            pass
        saved = 0
        for i, g in enumerate(self.groups, 1):
            size = os.path.getsize(g[0]) if os.path.exists(g[0]) else 0
            saved += size * (len(g) - 1)
            parent = self.tree.insert("", "end", open=True,
                                      text=f"Grup {i} — {len(g)} file")
            for j, p in enumerate(g):
                try:
                    st = os.stat(p)
                    info = (format_size(st.st_size),
                            time.strftime("%d-%m-%Y %H:%M", time.localtime(st.st_mtime)))
                except OSError:
                    info = ("-", "-")
                self.tree.insert(parent, "end", text=p,
                                 values=(*info, "disimpan" if j == 0 else "duplikat"))
        if self.groups:
            dups = sum(len(g) - 1 for g in self.groups)
            self.status.set(f"{len(self.groups)} grup, {dups} duplikat "
                            f"(±{format_size(saved)} bisa dihemat).")
        elif not self.is_running() and self.roots:
            self.status.set("Tidak ada duplikat.")
        state = "normal" if self.groups else "disabled"
        self.btn_move.configure(state=state)
        self.btn_report.configure(state=state)

    def _set_running(self, running):
        state = "disabled" if running else "normal"
        for b in (self.btn_start, self.btn_add, self.btn_clear):
            b.configure(state=state)
        self.btn_cancel.configure(state="normal" if running else "disabled")
        if running:
            self.progress.configure(value=0)
            self.btn_move.configure(state="disabled")
            self.btn_report.configure(state="disabled")

    def open_location(self):
        sel = self.tree.selection()
        path = self.tree.item(sel[0], "text") if sel else ""
        if os.path.exists(path):
            subprocess.Popen(["explorer", "/select,", path])

    def save_report(self):
        path = filedialog.asksaveasfilename(
            parent=self, title="Simpan laporan", defaultextension=".csv",
            initialfile="laporan_duplikat.csv", filetypes=[("CSV", "*.csv")])
        if path:
            duplicate_finder.write_report(self.groups, path)
            self.status.set(f"Laporan disimpan: {path}")

    def move(self):
        dups = sum(len(g) - 1 for g in self.groups)
        warn = "" if self.by_hash.get() else (
            "\n\nPERHATIAN: isi file tidak dibandingkan, jadi file bernama sama "
            "belum tentu isinya sama.")
        if not messagebox.askyesno(
                APP_TITLE, f"{dups} file berstatus \"duplikat\" akan dipindah ke folder "
                "yang Anda pilih berikutnya (bukan dihapus). Daftar lokasi asalnya "
                f"dicatat di daftar_pindahan.csv.{warn}\n\nLanjutkan?", parent=self):
            return
        dest = filedialog.askdirectory(title="Folder tujuan duplikat", parent=self)
        if not dest:
            return
        moved, errors = duplicate_finder.move_duplicates(
            self.groups, os.path.normpath(dest), self.roots)
        msg = f"{moved} duplikat dipindah ke {os.path.normpath(dest)}."
        if errors:
            msg += f"\n{len(errors)} gagal, misalnya:\n{errors[0][0]}: {errors[0][1]}"
        messagebox.showinfo(APP_TITLE, msg, parent=self)
        self.groups = [[g[0]] + [p for p, _ in errors if p in g] for g in self.groups]
        self.groups = [g for g in self.groups if len(g) > 1]
        self._show_groups()
        self.status.set(msg.splitlines()[0])


class App:
    def __init__(self, root):
        self.root = root
        root.title(APP_TITLE)
        s = root.winfo_fpixels("1i") / 96  # faktor scaling layar (125% -> 1.25)
        root.geometry(f"{int(780 * s)}x{int(700 * s)}")
        root.minsize(int(730 * s), int(620 * s))
        root.protocol("WM_DELETE_WINDOW", self.on_close)

        notebook = ttk.Notebook(root)
        notebook.pack(fill="both", expand=True, padx=8, pady=8)
        self.ocr_tab = OCRTab(notebook)
        self.compress_tab = CompressTab(notebook)
        self.merge_tab = MergeTab(notebook)
        notebook.add(self.ocr_tab, text="  OCR (PDF Searchable)  ")
        notebook.add(self.compress_tab, text="  Kompres PDF  ")
        self.image_tab = ImageTab(notebook)
        notebook.add(self.merge_tab, text="  Gabung PDF  ")
        notebook.add(self.image_tab, text="  Kompres Gambar  ")
        self.convert_tab = ConvertTab(notebook)
        notebook.add(self.convert_tab, text="  Ubah Format  ")
        self.video_tab = VideoTab(notebook)
        notebook.add(self.video_tab, text="  Kompres Video  ")
        self.dup_tab = DuplicateTab(notebook)
        notebook.add(self.dup_tab, text="  Cari Duplikat  ")
        self.tabs = (self.ocr_tab, self.compress_tab, self.merge_tab, self.image_tab,
                     self.convert_tab, self.video_tab, self.dup_tab)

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
