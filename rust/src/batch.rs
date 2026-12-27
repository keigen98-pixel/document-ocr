//! Kerangka tab batch: daftar file, lokasi hasil, pengaturan, progress, log, worker.
//! Port dari `BatchTab` di `pdf_tools_app.py`; tiap fitur mengisi trait `Feature`.

use crate::common::{find_files, format_size, unique_path};
use eframe::egui;
use rayon::prelude::*;
use std::collections::{HashMap, HashSet};
use std::path::{Path, PathBuf};
use std::sync::atomic::{AtomicBool, AtomicUsize, Ordering};
use std::sync::mpsc::{channel, Receiver};
use std::sync::Arc;
use std::time::Instant;

/// Kotak berjudul selebar area yang tersedia (ui.group bawaan menyusut ke isinya).
pub fn section<R>(ui: &mut egui::Ui, title: &str, add: impl FnOnce(&mut egui::Ui) -> R) -> R {
    ui.group(|ui| {
        ui.set_width(ui.available_width());
        ui.strong(title);
        add(ui)
    })
    .inner
}

/// Pasangan (input, output) tiap file. Nama hasil dipilih berurutan di sini, sebelum
/// proses paralel, agar dua file bernama sama tidak pernah mendapat nama hasil yang sama.
fn plan_jobs(
    files: &[PathBuf],
    roots: &HashMap<PathBuf, PathBuf>,
    out_dir: Option<&Path>,
    overwrite: bool,
    output_path: fn(&Path, Option<&Path>) -> PathBuf,
) -> Vec<(PathBuf, PathBuf)> {
    let mut taken = HashSet::new();
    files
        .iter()
        .map(|path| {
            if overwrite {
                return (path.clone(), path.clone());
            }
            // pertahankan struktur subfolder di folder hasil
            let dest = match (out_dir, roots.get(path), path.parent()) {
                (Some(d), Some(root), Some(parent)) => Some(d.join(parent.strip_prefix(root).unwrap_or(Path::new("")))),
                (d, _, _) => d.map(Path::to_path_buf),
            };
            (path.clone(), unique_path(&output_path(path, dest.as_deref()), &mut taken))
        })
        .collect()
}

pub trait Feature: 'static {
    const FILE_TITLE: &'static str;
    const OPTIONS_TITLE: &'static str;
    const EXTS: &'static [&'static str];
    const OUTPUT_HINT: &'static str; // contoh nama hasil, mis. "nama_file_kompres.jpg"
    const START_TEXT: &'static str;
    const ALLOW_OVERWRITE: bool;
    const ALLOW_MIN_SIZE: bool;
    type Opts: Clone + Send + Sync + 'static;

    fn options_ui(&mut self, ui: &mut egui::Ui);
    fn opts(&self) -> Self::Opts;
    fn output_path(input: &Path, out_dir: Option<&Path>) -> PathBuf;
    /// Proses satu file; kembalikan keterangan untuk log (mis. " → a.jpg (2 MB → 1 MB)").
    fn run_one(input: &Path, output: &Path, opts: &Self::Opts) -> Result<String, String>;
}

#[derive(PartialEq, Clone, Copy)]
enum OutMode {
    Same,
    Custom,
    Overwrite,
}

enum Event {
    Log(String),
    FileDone(Option<PathBuf>),
    Done { ok: usize, failed: usize, skipped: usize, cancelled: bool },
}

pub struct BatchTab<F: Feature> {
    feature: F,
    files: Vec<PathBuf>,
    roots: HashMap<PathBuf, PathBuf>, // file dari "Tambah Folder" → folder yang dipilih
    selected: HashSet<usize>,
    out_mode: OutMode,
    out_dir: String,
    min_size_on: bool,
    min_size_kb: u64,
    status: String,
    log: Vec<String>,
    done: usize,
    total: usize,
    last_output_dir: Option<PathBuf>,
    events: Option<Receiver<Event>>,
    cancel: Arc<AtomicBool>,
}

impl<F: Feature> BatchTab<F> {
    pub fn new(feature: F) -> Self {
        BatchTab {
            feature,
            files: Vec::new(),
            roots: HashMap::new(),
            selected: HashSet::new(),
            out_mode: OutMode::Same,
            out_dir: String::new(),
            min_size_on: false,
            min_size_kb: 500,
            status: format!("Siap. Tambahkan file lalu klik {}.", F::START_TEXT),
            log: Vec::new(),
            done: 0,
            total: 0,
            last_output_dir: None,
            events: None,
            cancel: Arc::new(AtomicBool::new(false)),
        }
    }

    fn running(&self) -> bool {
        self.events.is_some()
    }

    fn add_paths(&mut self, paths: impl IntoIterator<Item = PathBuf>) -> usize {
        let before = self.files.len();
        let mut seen: HashSet<PathBuf> = self.files.iter().cloned().collect();
        self.files.extend(paths.into_iter().filter(|p| seen.insert(p.clone())));
        self.files.len() - before
    }

    pub fn ui(&mut self, ui: &mut egui::Ui) {
        self.poll_events(ui.ctx());
        let running = self.running();

        egui::Panel::bottom("batch-actions").show(ui, |ui| {
            ui.horizontal(|ui| {
                let can_open = !running && self.last_output_dir.is_some();
                if ui.add_enabled(can_open, egui::Button::new("Buka Folder Hasil")).clicked() {
                    if let Some(d) = &self.last_output_dir {
                        let _ = std::process::Command::new("explorer").arg(d).spawn();
                    }
                }
                ui.with_layout(egui::Layout::right_to_left(egui::Align::Center), |ui| {
                    if ui.add_enabled(!running, egui::Button::new(F::START_TEXT)).clicked() {
                        self.start(ui.ctx().clone());
                    }
                    if ui.add_enabled(running, egui::Button::new("Batal")).clicked() {
                        self.cancel.store(true, Ordering::Relaxed);
                        self.status = "Membatalkan...".into();
                    }
                });
            });
        });

        section(ui, F::FILE_TITLE, |ui| {
            // show_rows: hanya baris yang terlihat yang digambar (ribuan file tetap ringan)
            let row_h = ui.text_style_height(&egui::TextStyle::Body) + ui.spacing().item_spacing.y;
            egui::ScrollArea::vertical().id_salt("files").max_height(110.0).auto_shrink([false, true]).show_rows(ui, row_h, self.files.len(), |ui, range| {
                for i in range {
                    let sel = self.selected.contains(&i);
                    // klik = pilih, klik lagi = batal pilih
                    if ui.selectable_label(sel, self.files[i].display().to_string()).clicked() && !self.selected.remove(&i) {
                        self.selected.insert(i);
                    }
                }
            });
            ui.add_enabled_ui(!running, |ui| {
                ui.horizontal(|ui| {
                    if ui.button("Tambah File...").clicked() {
                        if let Some(paths) = rfd::FileDialog::new().set_title("Pilih file").add_filter("File yang didukung", F::EXTS).pick_files() {
                            self.add_paths(paths);
                        }
                    }
                    if ui.button("Tambah Folder...").clicked() {
                        if let Some(folder) = rfd::FileDialog::new().set_title("Pilih folder").pick_folder() {
                            let found = find_files(&folder, F::EXTS);
                            for p in &found {
                                self.roots.entry(p.clone()).or_insert_with(|| folder.clone());
                            }
                            let n = self.add_paths(found.clone());
                            self.status = if found.is_empty() {
                                format!("Tidak ada file {} di folder itu.", F::EXTS.join(", "))
                            } else {
                                format!("{n} file baru ditambahkan dari folder (termasuk subfolder).")
                            };
                        }
                    }
                    if ui.button("Hapus Terpilih").clicked() {
                        let mut i = 0;
                        self.files.retain(|_| {
                            i += 1;
                            !self.selected.contains(&(i - 1))
                        });
                        self.selected.clear();
                    }
                    if ui.button("Kosongkan").clicked() {
                        self.files.clear();
                        self.roots.clear();
                        self.selected.clear();
                    }
                });
            });
        });

        section(ui, "2. Lokasi hasil", |ui| {
            ui.radio_value(&mut self.out_mode, OutMode::Same, format!("Sama dengan file asli ({})", F::OUTPUT_HINT));
            ui.horizontal(|ui| {
                ui.radio_value(&mut self.out_mode, OutMode::Custom, "Folder lain:");
                ui.add(egui::TextEdit::singleline(&mut self.out_dir).desired_width(ui.available_width() - 70.0));
                if ui.button("Pilih...").clicked() {
                    if let Some(d) = rfd::FileDialog::new().set_title("Pilih folder hasil").pick_folder() {
                        self.out_dir = d.display().to_string();
                        self.out_mode = OutMode::Custom;
                    }
                }
            });
            if F::ALLOW_OVERWRITE {
                ui.radio_value(&mut self.out_mode, OutMode::Overwrite, "Timpa file asli (file asli diganti hasil kompres)");
            }
        });

        section(ui, F::OPTIONS_TITLE, |ui| {
            self.feature.options_ui(ui);
            if F::ALLOW_MIN_SIZE {
                ui.horizontal(|ui| {
                    ui.checkbox(&mut self.min_size_on, "Lewati file yang lebih kecil dari");
                    ui.add(egui::DragValue::new(&mut self.min_size_kb).range(1..=10_000_000).speed(10));
                    ui.label("KB");
                });
            }
        });

        section(ui, "Proses", |ui| {
            ui.label(&self.status);
            ui.add(egui::ProgressBar::new(self.done as f32 / self.total.max(1) as f32).show_percentage());
            let row_h = ui.text_style_height(&egui::TextStyle::Body) + ui.spacing().item_spacing.y;
            egui::ScrollArea::vertical().id_salt("log").stick_to_bottom(true).auto_shrink(false).show_rows(ui, row_h, self.log.len(), |ui, range| {
                for line in &self.log[range] {
                    ui.label(line);
                }
            });
        });
    }

    fn start(&mut self, ctx: egui::Context) {
        let warn = |msg: &str| {
            rfd::MessageDialog::new().set_title(crate::APP_TITLE).set_level(rfd::MessageLevel::Warning).set_description(msg).show();
        };
        if self.files.is_empty() {
            return warn("Belum ada file yang dipilih.");
        }
        let out_dir = match self.out_mode {
            OutMode::Custom if self.out_dir.trim().is_empty() => return warn("Pilih folder hasil terlebih dahulu."),
            OutMode::Custom => Some(PathBuf::from(self.out_dir.trim())),
            _ => None,
        };
        let overwrite = self.out_mode == OutMode::Overwrite;
        if overwrite {
            let answer = rfd::MessageDialog::new()
                .set_title(crate::APP_TITLE)
                .set_level(rfd::MessageLevel::Warning)
                .set_description(format!("{} file asli akan ditimpa dan tidak bisa dikembalikan. Lanjutkan?", self.files.len()))
                .set_buttons(rfd::MessageButtons::YesNo)
                .show();
            if answer != rfd::MessageDialogResult::Yes {
                return;
            }
        }
        let min_bytes = if F::ALLOW_MIN_SIZE && self.min_size_on { self.min_size_kb * 1024 } else { 0 };

        self.cancel.store(false, Ordering::Relaxed);
        self.log.clear();
        self.done = 0;
        self.total = self.files.len();
        self.status = "Memproses...".into();
        let (tx, rx) = channel();
        self.events = Some(rx);
        let jobs = plan_jobs(&self.files, &self.roots, out_dir.as_deref(), overwrite, F::output_path);
        let (opts, cancel) = (self.feature.opts(), self.cancel.clone());

        std::thread::spawn(move || {
            let send = |e| {
                let _ = tx.send(e);
                ctx.request_repaint();
            };
            let (ok, failed, skipped) = (AtomicUsize::new(0), AtomicUsize::new(0), AtomicUsize::new(0));
            // Gambar diproses paralel di semua core; urutan log mengikuti selesainya file.
            jobs.par_iter().for_each(|(path, output)| {
                if cancel.load(Ordering::Relaxed) {
                    return;
                }
                let name = path.file_name().unwrap_or_default().to_string_lossy();
                if min_bytes > 0 {
                    if let Ok(size) = std::fs::metadata(path).map(|m| m.len()) {
                        if size < min_bytes {
                            skipped.fetch_add(1, Ordering::Relaxed);
                            send(Event::Log(format!("– {name}: dilewati ({}, di bawah batas {})", format_size(size), format_size(min_bytes))));
                            send(Event::FileDone(None));
                            return;
                        }
                    }
                }
                let t0 = Instant::now();
                // panic di satu file tidak boleh menghentikan batch / membuat UI macet
                let result = std::panic::catch_unwind(std::panic::AssertUnwindSafe(|| F::run_one(path, output, &opts)))
                    .unwrap_or_else(|_| Err("Kesalahan tak terduga saat memproses file ini.".into()));
                match result {
                    Ok(detail) => {
                        ok.fetch_add(1, Ordering::Relaxed);
                        send(Event::Log(format!("✔ {name}{detail} [{:.0} detik]", t0.elapsed().as_secs_f32())));
                        send(Event::FileDone(output.exists().then(|| output.parent().map(Path::to_path_buf)).flatten()));
                    }
                    Err(e) => {
                        failed.fetch_add(1, Ordering::Relaxed);
                        send(Event::Log(format!("✖ {name}: {e}")));
                        send(Event::FileDone(None));
                    }
                }
            });
            send(Event::Done {
                ok: ok.into_inner(),
                failed: failed.into_inner(),
                skipped: skipped.into_inner(),
                cancelled: cancel.load(Ordering::Relaxed),
            });
        });
    }

    fn poll_events(&mut self, ctx: &egui::Context) {
        let Some(rx) = &self.events else { return };
        let mut finished = false;
        while let Ok(ev) = rx.try_recv() {
            match ev {
                Event::Log(s) => self.log.push(s),
                Event::FileDone(dir) => {
                    self.done += 1;
                    self.status = format!("File {}/{} selesai", self.done, self.total);
                    if dir.is_some() {
                        self.last_output_dir = dir;
                    }
                }
                Event::Done { ok, failed, skipped, cancelled } => {
                    let mut msg = format!("Selesai: {ok} berhasil, {failed} gagal");
                    if skipped > 0 {
                        msg += &format!(", {skipped} dilewati (terlalu kecil)");
                    }
                    msg.push('.');
                    if cancelled {
                        msg = format!("Dibatalkan. {ok} file sudah selesai.");
                    }
                    self.log.push(msg.clone());
                    self.status = msg;
                    finished = true;
                }
            }
        }
        if finished {
            self.events = None;
        } else {
            ctx.request_repaint_after(std::time::Duration::from_millis(100));
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn out(input: &Path, dir: Option<&Path>) -> PathBuf {
        crate::images::default_output_path(input, dir)
    }

    #[test]
    fn same_names_from_different_folders_get_distinct_outputs() {
        let dir = tempfile::tempdir().unwrap();
        let (hp1, hp2, hasil) = (dir.path().join("HP1"), dir.path().join("HP2"), dir.path().join("hasil"));
        let files = vec![hp1.join("IMG_0001.JPG"), hp2.join("img_0001.jpg"), hp2.join("sub").join("IMG_0001.JPG")];
        let roots: HashMap<_, _> = [(files[0].clone(), hp1.clone()), (files[1].clone(), hp2.clone()), (files[2].clone(), hp2.clone())].into();

        let jobs = plan_jobs(&files, &roots, Some(&hasil), false, out);

        let outputs: Vec<_> = jobs.iter().map(|(_, o)| o.strip_prefix(&hasil).unwrap().to_string_lossy().replace('\\', "/")).collect();
        // file 1 & 2 sama-sama di akar folder (nama beda huruf besar-kecil = file sama di Windows)
        assert_eq!(outputs, ["IMG_0001_kompres.JPG", "img_0001_kompres (2).jpg", "sub/IMG_0001_kompres.JPG"]);
    }

    #[test]
    fn overwrite_keeps_input_as_output() {
        let files = vec![PathBuf::from("a.jpg")];
        assert_eq!(plan_jobs(&files, &HashMap::new(), None, true, out), [(files[0].clone(), files[0].clone())]);
    }
}
