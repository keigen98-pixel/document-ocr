#![windows_subsystem = "windows"]

mod batch;
mod common;
mod duplicates;
mod images;

use batch::{section, BatchTab, Feature};
use common::format_size;
use duplicates::{KeepRule, Options, TYPE_FILTERS};
use eframe::egui;
use std::collections::HashMap;
use std::path::{Path, PathBuf};
use std::sync::atomic::{AtomicBool, Ordering};
use std::sync::mpsc::{channel, Receiver};
use std::sync::Arc;

const APP_TITLE: &str = "File Tools Portable";

fn main() -> eframe::Result {
    let options = eframe::NativeOptions {
        viewport: egui::ViewportBuilder::default().with_inner_size([900.0, 700.0]),
        ..Default::default()
    };
    eframe::run_native(APP_TITLE, options, Box::new(|_| Ok(Box::<App>::default())))
}

#[derive(PartialEq, Clone, Copy)]
enum Tab {
    Images,
    Duplicates,
    Upcoming(&'static str),
}

struct App {
    tab: Tab,
    images: BatchTab<ImageFeature>,
    dup: DuplicateTab,
}

impl Default for App {
    fn default() -> Self {
        App { tab: Tab::Images, images: BatchTab::new(ImageFeature { level: images::Level::Medium }), dup: DuplicateTab::default() }
    }
}

impl eframe::App for App {
    fn ui(&mut self, ui: &mut egui::Ui, _frame: &mut eframe::Frame) {
        egui::Panel::top("tabs").show(ui, |ui| {
            ui.horizontal(|ui| {
                // Tab lain menyusul per fase (lihat ROADMAP.md); sementara pakai versi Python.
                for name in ["OCR (PDF Searchable)", "Kompres PDF", "Gabung PDF"] {
                    ui.selectable_value(&mut self.tab, Tab::Upcoming(name), name);
                }
                ui.selectable_value(&mut self.tab, Tab::Images, "Kompres Gambar");
                ui.selectable_value(&mut self.tab, Tab::Upcoming("Kompres Video"), "Kompres Video");
                ui.selectable_value(&mut self.tab, Tab::Duplicates, "Cari Duplikat");
            });
        });
        egui::CentralPanel::default().show(ui, |ui| match self.tab {
            Tab::Images => self.images.ui(ui),
            Tab::Duplicates => self.dup.ui(ui),
            Tab::Upcoming(name) => {
                ui.heading(name);
                ui.label("Fitur ini belum tersedia di versi Rust. Sementara pakai versi Python (File-Tools.exe).");
            }
        });
    }
}

struct ImageFeature {
    level: images::Level,
}

impl Feature for ImageFeature {
    const FILE_TITLE: &'static str = "1. Gambar yang akan dikompres (JPG / PNG / WebP)";
    const OPTIONS_TITLE: &'static str = "3. Tingkat kompresi";
    const EXTS: &'static [&'static str] = images::SUPPORTED_EXTS;
    const OUTPUT_HINT: &'static str = "nama_file_kompres.jpg";
    const START_TEXT: &'static str = "Mulai Kompres";
    const ALLOW_OVERWRITE: bool = true;
    const ALLOW_MIN_SIZE: bool = true;
    type Opts = images::Level;

    fn options_ui(&mut self, ui: &mut egui::Ui) {
        egui::Grid::new("levels").num_columns(2).show(ui, |ui| {
            for level in images::Level::ALL {
                ui.radio_value(&mut self.level, level, level.label());
                ui.weak(level.description());
                ui.end_row();
            }
        });
    }

    fn opts(&self) -> images::Level {
        self.level
    }

    fn output_path(input: &Path, out_dir: Option<&Path>) -> PathBuf {
        images::default_output_path(input, out_dir)
    }

    fn run_one(input: &Path, output: &Path, level: &images::Level) -> Result<String, String> {
        let r = images::compress_image(input, output, *level)?;
        Ok(match r.output {
            None => format!(": sudah optimal ({}), file tidak diubah", format_size(r.original)),
            Some(out) => format!(
                " → {} ({} → {}, hemat {}%)",
                out.file_name().unwrap_or_default().to_string_lossy(),
                format_size(r.original),
                format_size(r.compressed),
                (r.original - r.compressed) * 100 / r.original
            ),
        })
    }
}

enum Event {
    Status(String),
    Progress(usize, usize, String),
    Done(Vec<Vec<PathBuf>>, HashMap<PathBuf, PathBuf>),
    Idle,
}

/// Baris tabel hasil; `path` kosong = judul grup.
struct Row {
    text: String,
    path: Option<PathBuf>,
    size: String,
    date: String,
    state: &'static str,
}

struct DuplicateTab {
    folders: Vec<PathBuf>,
    opts: Options,
    type_filter: usize,
    keep_rule: KeepRule,
    groups: Vec<Vec<PathBuf>>,
    roots: HashMap<PathBuf, PathBuf>,
    rows: Vec<Row>,
    selected: Option<PathBuf>,
    status: String,
    progress: f32,
    events: Option<Receiver<Event>>,
    cancel: Arc<AtomicBool>,
}

impl Default for DuplicateTab {
    fn default() -> Self {
        DuplicateTab {
            folders: Vec::new(),
            opts: Options { by_hash: true, ignore_copy_suffix: true, ..Default::default() },
            type_filter: 0,
            keep_rule: KeepRule::Oldest,
            groups: Vec::new(),
            roots: HashMap::new(),
            rows: Vec::new(),
            selected: None,
            status: "Tambahkan folder lalu klik Cari Duplikat.".into(),
            progress: 0.0,
            events: None,
            cancel: Arc::new(AtomicBool::new(false)),
        }
    }
}

fn warn(msg: &str) {
    rfd::MessageDialog::new().set_title(APP_TITLE).set_level(rfd::MessageLevel::Warning).set_description(msg).show();
}

impl DuplicateTab {
    fn running(&self) -> bool {
        self.events.is_some()
    }

    fn ui(&mut self, ui: &mut egui::Ui) {
        self.poll_events(ui.ctx());
        let running = self.running();

        section(ui, "1. Folder yang dicari (termasuk subfolder)", |ui| {
            for f in &self.folders {
                ui.label(f.display().to_string());
            }
            ui.add_enabled_ui(!running, |ui| {
                ui.horizontal(|ui| {
                    if ui.button("Tambah Folder...").clicked() {
                        if let Some(f) = rfd::FileDialog::new().set_title("Pilih folder").pick_folder() {
                            if !self.folders.contains(&f) {
                                self.folders.push(f);
                            }
                        }
                    }
                    if ui.button("Kosongkan").clicked() {
                        self.folders.clear();
                    }
                });
            });
        });

        section(ui, "2. Dianggap duplikat bila sama...", |ui| {
            ui.horizontal(|ui| {
                ui.checkbox(&mut self.opts.by_hash, "Isi file (hash, paling akurat)");
                ui.checkbox(&mut self.opts.by_name, "Nama file");
                ui.checkbox(&mut self.opts.by_ext, "Ekstensi / tipe file");
            });
            ui.checkbox(&mut self.opts.ignore_copy_suffix, "Abaikan akhiran salinan pada nama: (2), - Copy, - Salinan");
            ui.horizontal(|ui| {
                ui.label("Jenis file:");
                egui::ComboBox::from_id_salt("type").selected_text(TYPE_FILTERS[self.type_filter].0).show_ui(ui, |ui| {
                    for (i, (name, _)) in TYPE_FILTERS.iter().enumerate() {
                        ui.selectable_value(&mut self.type_filter, i, *name);
                    }
                });
                ui.label("   File yang disimpan:");
                let before = self.keep_rule;
                egui::ComboBox::from_id_salt("keep").selected_text(self.keep_rule.label()).show_ui(ui, |ui| {
                    for r in KeepRule::ALL {
                        ui.selectable_value(&mut self.keep_rule, r, r.label());
                    }
                });
                if before != self.keep_rule {
                    self.show_groups();
                }
                ui.with_layout(egui::Layout::right_to_left(egui::Align::Center), |ui| {
                    if ui.add_enabled(!running, egui::Button::new("Cari Duplikat")).clicked() {
                        self.start(ui.ctx().clone());
                    }
                    if ui.add_enabled(running, egui::Button::new("Batal")).clicked() {
                        self.cancel.store(true, Ordering::Relaxed);
                    }
                });
            });
        });

        let has_groups = !self.groups.is_empty() && !running;
        egui::Panel::bottom("dup-actions").show(ui, |ui| {
            ui.with_layout(egui::Layout::right_to_left(egui::Align::Center), |ui| {
                if ui.add_enabled(has_groups, egui::Button::new("Pindahkan Duplikat ke Folder...")).clicked() {
                    self.move_duplicates();
                }
                if ui.add_enabled(has_groups, egui::Button::new("Simpan Laporan CSV...")).clicked() {
                    self.save_report();
                }
            });
        });

        ui.strong("3. Hasil (klik dua kali untuk membuka lokasi)");
        ui.label(&self.status);
        ui.add(egui::ProgressBar::new(self.progress));
        self.results_table(ui);
    }

    fn results_table(&mut self, ui: &mut egui::Ui) {
        let row_h = ui.text_style_height(&egui::TextStyle::Body) + 4.0;
        let widths = [80.0, 120.0, 80.0];
        egui::ScrollArea::both().auto_shrink(false).show_rows(ui, row_h, self.rows.len(), |ui, range| {
            for row in &self.rows[range] {
                ui.horizontal(|ui| {
                    let file_w = (ui.available_width() - widths.iter().sum::<f32>() - 24.0).max(200.0);
                    let selected = row.path.is_some() && row.path == self.selected;
                    let label = egui::Button::selectable(selected, if row.path.is_some() { egui::RichText::new(&row.text) } else { egui::RichText::new(&row.text).strong() });
                    let resp = ui.add_sized([file_w, row_h], label);
                    if let Some(p) = &row.path {
                        if resp.clicked() {
                            self.selected = Some(p.clone());
                        }
                        if resp.double_clicked() && p.exists() {
                            let _ = std::process::Command::new("explorer").arg("/select,").arg(p).spawn();
                        }
                    }
                    for (text, w) in [&row.size, &row.date, &row.state.to_string()].into_iter().zip(widths) {
                        ui.add_sized([w, row_h], egui::Label::new(text.as_str()));
                    }
                });
            }
        });
    }

    fn start(&mut self, ctx: egui::Context) {
        if self.folders.is_empty() {
            return warn("Tambahkan folder dulu.");
        }
        if !(self.opts.by_hash || self.opts.by_name) {
            return warn("Centang minimal \"Isi file\" atau \"Nama file\".");
        }
        self.cancel.store(false, Ordering::Relaxed);
        self.groups.clear();
        self.roots.clear();
        self.show_groups();
        self.progress = 0.0;
        let (tx, rx) = channel();
        self.events = Some(rx);
        let (folders, exts, opts, cancel) = (self.folders.clone(), TYPE_FILTERS[self.type_filter].1, self.opts, self.cancel.clone());
        std::thread::spawn(move || {
            let send = |e| {
                let _ = tx.send(e);
                ctx.request_repaint();
            };
            send(Event::Status("Memindai folder...".into()));
            let files = duplicates::scan(&folders, exts);
            send(Event::Status(format!("{} file ditemukan, membandingkan...", files.len())));
            let progress = |d, t, n: &str| send(Event::Progress(d, t, n.to_string()));
            match duplicates::find_duplicates(&files, opts, &progress, &cancel) {
                Ok(groups) => {
                    let roots = files.into_iter().map(|(p, r, _)| (p, r)).collect();
                    send(Event::Done(groups, roots));
                }
                Err(e) => send(Event::Status(e.to_string())),
            }
            send(Event::Idle);
        });
    }

    fn poll_events(&mut self, ctx: &egui::Context) {
        let Some(rx) = &self.events else { return };
        let mut done = None;
        let mut idle = false;
        while let Ok(ev) = rx.try_recv() {
            match ev {
                Event::Status(s) => self.status = s,
                Event::Progress(d, t, name) => {
                    self.progress = d as f32 / t.max(1) as f32;
                    self.status = format!("Menghitung hash {d}/{t}: {name}");
                }
                Event::Done(g, r) => done = Some((g, r)),
                Event::Idle => idle = true,
            }
        }
        if idle {
            self.events = None;
        }
        if let Some((g, r)) = done {
            self.groups = g;
            self.roots = r;
            self.show_groups();
        }
        if self.running() {
            ctx.request_repaint_after(std::time::Duration::from_millis(100));
        }
    }

    /// Isi tabel; elemen pertama tiap grup (menurut aturan simpan) = disimpan.
    fn show_groups(&mut self) {
        // file berubah sejak dicari → urutan lama dipertahankan
        if let Ok(g) = self.groups.iter().map(|g| duplicates::order_group(g, self.keep_rule)).collect() {
            self.groups = g;
        }
        self.rows.clear();
        let mut saved = 0;
        for (i, g) in self.groups.iter().enumerate() {
            saved += std::fs::metadata(&g[0]).map(|m| m.len()).unwrap_or(0) * (g.len() as u64 - 1);
            self.rows.push(Row { text: format!("Grup {} — {} file", i + 1, g.len()), path: None, size: String::new(), date: String::new(), state: "" });
            for (j, p) in g.iter().enumerate() {
                let (size, date) = match std::fs::metadata(p) {
                    Ok(m) => (
                        format_size(m.len()),
                        m.modified().map(|t| chrono::DateTime::<chrono::Local>::from(t).format("%d-%m-%Y %H:%M").to_string()).unwrap_or_default(),
                    ),
                    Err(_) => ("-".into(), "-".into()),
                };
                self.rows.push(Row { text: format!("    {}", p.display()), path: Some(p.clone()), size, date, state: if j == 0 { "disimpan" } else { "duplikat" } });
            }
        }
        if !self.groups.is_empty() {
            let dups: usize = self.groups.iter().map(|g| g.len() - 1).sum();
            self.status = format!("{} grup, {} duplikat (±{} bisa dihemat).", self.groups.len(), dups, format_size(saved));
        } else if !self.running() && !self.roots.is_empty() {
            self.status = "Tidak ada duplikat.".into();
        }
    }

    fn save_report(&mut self) {
        let Some(path) = rfd::FileDialog::new().set_title("Simpan laporan").set_file_name("laporan_duplikat.csv").add_filter("CSV", &["csv"]).save_file() else { return };
        self.status = match duplicates::write_report(&self.groups, &path) {
            Ok(()) => format!("Laporan disimpan: {}", path.display()),
            Err(e) => format!("Gagal menyimpan laporan: {e}"),
        };
    }

    fn move_duplicates(&mut self) {
        let dups: usize = self.groups.iter().map(|g| g.len() - 1).sum();
        let caution = if self.opts.by_hash { "" } else { "\n\nPERHATIAN: isi file tidak dibandingkan, jadi file bernama sama belum tentu isinya sama." };
        let ok = rfd::MessageDialog::new()
            .set_title(APP_TITLE)
            .set_description(format!("{dups} file berstatus \"duplikat\" akan dipindah ke folder yang Anda pilih berikutnya (bukan dihapus). Daftar lokasi asalnya dicatat di daftar_pindahan.csv.{caution}\n\nLanjutkan?"))
            .set_buttons(rfd::MessageButtons::YesNo)
            .show();
        if ok != rfd::MessageDialogResult::Yes {
            return;
        }
        let Some(dest) = rfd::FileDialog::new().set_title("Folder tujuan duplikat").pick_folder() else { return };
        let msg = match duplicates::move_duplicates(&self.groups, &dest, &self.roots) {
            Ok((moved, errors)) => {
                let mut msg = format!("{moved} duplikat dipindah ke {}.", dest.display());
                if let Some((p, e)) = errors.first() {
                    msg += &format!("\n{} gagal, misalnya:\n{}: {e}", errors.len(), p.display());
                }
                // sisakan hanya file yang gagal dipindah
                let failed: Vec<&PathBuf> = errors.iter().map(|(p, _)| p).collect();
                self.groups = self.groups.iter()
                    .map(|g| std::iter::once(g[0].clone()).chain(g[1..].iter().filter(|p| failed.contains(p)).cloned()).collect::<Vec<_>>())
                    .filter(|g| g.len() > 1)
                    .collect();
                msg
            }
            Err(e) => format!("Gagal memindahkan: {e}"),
        };
        rfd::MessageDialog::new().set_title(APP_TITLE).set_description(&msg).show();
        self.show_groups();
        self.status = msg.lines().next().unwrap_or_default().to_string();
    }
}
