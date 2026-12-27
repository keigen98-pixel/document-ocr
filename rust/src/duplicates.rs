//! Cari file duplikat berdasarkan nama, ekstensi, dan/atau isi (SHA-256).
//! Port dari `duplicate_finder.py`; perilaku dan format CSV dibuat sama.

use crate::common::{ext_of, unique_path, TEMP_PREFIX};
use rayon::prelude::*;
use regex::Regex;
use sha2::{Digest, Sha256};
use std::collections::HashMap;
use std::fs::{self, File, OpenOptions};
use std::io::{self, Read, Write};
use std::path::{Path, PathBuf};
use std::sync::atomic::{AtomicBool, AtomicUsize, Ordering};
use std::sync::LazyLock;
use std::time::SystemTime;

const BOM: &[u8] = b"\xEF\xBB\xBF"; // Excel butuh BOM agar UTF-8 terbaca benar

pub const TYPE_FILTERS: &[(&str, &[&str])] = &[
    ("Semua file", &[]),
    ("Gambar", &["jpg", "jpeg", "png", "webp", "gif", "bmp", "tif", "tiff", "heic"]),
    ("PDF", &["pdf"]),
    ("Dokumen Office / teks", &["doc", "docx", "xls", "xlsx", "ppt", "pptx", "txt", "csv"]),
    ("Video", &["mp4", "mov", "avi", "mkv", "wmv"]),
    ("Audio", &["mp3", "wav", "m4a", "flac", "aac"]),
];

#[derive(Clone, Copy, PartialEq, Eq, Debug)]
pub enum KeepRule {
    Oldest,
    Newest,
    Shortest,
}

impl KeepRule {
    pub const ALL: [KeepRule; 3] = [KeepRule::Oldest, KeepRule::Newest, KeepRule::Shortest];
    pub fn label(self) -> &'static str {
        match self {
            KeepRule::Oldest => "Terlama",
            KeepRule::Newest => "Terbaru",
            KeepRule::Shortest => "Path terpendek",
        }
    }
}

// "foto (2)", "foto - Copy", "foto - Salinan (3)" → "foto"
static COPY_SUFFIX_RE: LazyLock<Regex> = LazyLock::new(|| {
    Regex::new(r"(?i)(\s*\(\d+\)|\s*-\s*(copy|salinan)(\s*\(\d+\))?)+$").unwrap()
});

#[derive(Debug, PartialEq)]
pub enum Error {
    Cancelled,
    NoCriteria,
}

impl std::fmt::Display for Error {
    fn fmt(&self, f: &mut std::fmt::Formatter) -> std::fmt::Result {
        f.write_str(match self {
            Error::Cancelled => "Dibatalkan.",
            Error::NoCriteria => "Pilih minimal kriteria nama atau isi file.",
        })
    }
}

#[derive(Clone, Copy, Default)]
pub struct Options {
    pub by_name: bool,
    pub by_ext: bool,
    pub by_hash: bool,
    pub ignore_copy_suffix: bool,
}

/// Semua file (>0 byte) di `folders` dan subfoldernya → (path, folder_asal, ukuran).
pub fn scan(folders: &[PathBuf], exts: &[&str]) -> Vec<(PathBuf, PathBuf, u64)> {
    let mut seen = std::collections::HashSet::new();
    let mut out = Vec::new();
    for root in folders {
        let walker = walkdir::WalkDir::new(root)
            .sort_by(|a, b| a.file_name().to_ascii_lowercase().cmp(&b.file_name().to_ascii_lowercase()));
        for entry in walker.into_iter().filter_map(Result::ok) {
            if !entry.file_type().is_file() {
                continue;
            }
            let name = entry.file_name().to_string_lossy();
            if name.starts_with(TEMP_PREFIX) || (!exts.is_empty() && !exts.contains(&ext_of(entry.path()).as_str())) {
                continue;
            }
            // file hilang/terkunci saat dipindai dilewati
            let Ok(size) = entry.metadata().map(|m| m.len()) else { continue };
            if size > 0 && seen.insert(entry.path().to_path_buf()) {
                out.push((entry.path().to_path_buf(), root.clone(), size));
            }
        }
    }
    out
}

pub fn file_hash(path: &Path, cancel: &AtomicBool) -> Result<io::Result<Vec<u8>>, Error> {
    let mut f = match File::open(path) {
        Ok(f) => f,
        Err(e) => return Ok(Err(e)),
    };
    let mut h = Sha256::new();
    let mut buf = vec![0u8; 1024 * 1024];
    loop {
        if cancel.load(Ordering::Relaxed) {
            return Err(Error::Cancelled);
        }
        match f.read(&mut buf) {
            Ok(0) => break,
            Ok(n) => h.update(&buf[..n]),
            Err(e) => return Ok(Err(e)),
        }
    }
    Ok(Ok(h.finalize().to_vec()))
}

/// Kelompok file yang cocok pada semua kriteria terpilih. Hash dihitung paralel.
/// `progress(selesai, total, nama_file)` dipanggil dari banyak thread.
pub fn find_duplicates(
    files: &[(PathBuf, PathBuf, u64)],
    opts: Options,
    progress: &(dyn Fn(usize, usize, &str) + Sync),
    cancel: &AtomicBool,
) -> Result<Vec<Vec<PathBuf>>, Error> {
    if !(opts.by_name || opts.by_hash) {
        return Err(Error::NoCriteria);
    }
    let mut index: HashMap<(Option<String>, Option<String>, Option<u64>), usize> = HashMap::new();
    let mut groups: Vec<Vec<PathBuf>> = Vec::new();
    for (p, _, size) in files {
        let mut stem = p.file_stem().map(|s| s.to_string_lossy().into_owned()).unwrap_or_default();
        if opts.ignore_copy_suffix {
            stem = COPY_SUFFIX_RE.replace(&stem, "").into_owned();
        }
        let key = (
            opts.by_name.then(|| stem.to_lowercase()),
            opts.by_ext.then(|| ext_of(p)),
            opts.by_hash.then_some(*size), // beda ukuran = pasti beda isi
        );
        let i = *index.entry(key).or_insert_with(|| {
            groups.push(Vec::new());
            groups.len() - 1
        });
        groups[i].push(p.clone());
    }
    groups.retain(|g| g.len() > 1);
    if !opts.by_hash {
        return Ok(groups);
    }

    let total: usize = groups.iter().map(Vec::len).sum();
    let done = AtomicUsize::new(0);
    let hashes: Vec<Vec<Option<Vec<u8>>>> = groups
        .par_iter()
        .map(|g| {
            g.par_iter()
                .map(|p| {
                    let h = file_hash(p, cancel)?.ok(); // file tak terbaca dilewati
                    let d = done.fetch_add(1, Ordering::Relaxed) + 1;
                    progress(d, total, &p.file_name().unwrap_or_default().to_string_lossy());
                    Ok(h)
                })
                .collect::<Result<_, Error>>()
        })
        .collect::<Result<_, Error>>()?;

    let mut result = Vec::new();
    for (g, hs) in groups.into_iter().zip(hashes) {
        let mut order: Vec<Vec<u8>> = Vec::new();
        let mut by_digest: HashMap<Vec<u8>, Vec<PathBuf>> = HashMap::new();
        for (p, h) in g.into_iter().zip(hs) {
            let Some(h) = h else { continue };
            if !by_digest.contains_key(&h) {
                order.push(h.clone());
            }
            by_digest.entry(h).or_default().push(p);
        }
        result.extend(order.into_iter().filter_map(|h| by_digest.remove(&h)).filter(|x| x.len() > 1));
    }
    Ok(result)
}

/// Urutkan kelompok: elemen pertama = file yang disimpan.
pub fn order_group(group: &[PathBuf], rule: KeepRule) -> io::Result<Vec<PathBuf>> {
    let mtime = |p: &Path| -> io::Result<SystemTime> { fs::metadata(p)?.modified() };
    let mut keyed = group
        .iter()
        .map(|p| Ok((mtime(p)?, p.clone())))
        .collect::<io::Result<Vec<_>>>()?;
    match rule {
        KeepRule::Oldest => keyed.sort_by(|a, b| a.0.cmp(&b.0)),
        KeepRule::Newest => keyed.sort_by(|a, b| b.0.cmp(&a.0)),
        KeepRule::Shortest => keyed.sort_by_cached_key(|(_, p)| {
            let s = p.to_string_lossy();
            (s.chars().count(), s.to_lowercase())
        }),
    }
    Ok(keyed.into_iter().map(|(_, p)| p).collect())
}

fn move_file(from: &Path, to: &Path) -> io::Result<()> {
    if let Err(e) = fs::rename(from, to) {
        // beda drive: salin lalu hapus; bila salin gagal di tengah atau asli tak bisa
        // dihapus, buang salinannya (asli tetap utuh)
        if fs::copy(from, to).is_err() {
            let _ = fs::remove_file(to);
            return Err(e);
        }
        if let Err(e) = fs::remove_file(from) {
            let _ = fs::remove_file(to);
            return Err(e);
        }
    }
    Ok(())
}

/// Pindahkan semua kecuali elemen pertama tiap kelompok ke `dest`, dengan struktur
/// folder asal. Dicatat di `dest/daftar_pindahan.csv` agar bisa dikembalikan.
pub fn move_duplicates(
    groups: &[Vec<PathBuf>],
    dest: &Path,
    roots: &HashMap<PathBuf, PathBuf>,
) -> io::Result<(usize, Vec<(PathBuf, String)>)> {
    fs::create_dir_all(dest)?;
    let log_path = dest.join("daftar_pindahan.csv");
    let new_log = !log_path.exists();
    let mut file = OpenOptions::new().create(true).append(true).open(&log_path)?;
    if new_log {
        file.write_all(BOM)?;
    }
    let mut w = csv::Writer::from_writer(file);
    if new_log {
        w.write_record(["lokasi_asli", "lokasi_baru"])?;
    }
    let (mut moved, mut errors) = (0, Vec::new());
    let mut taken = std::collections::HashSet::new();
    for p in groups.iter().flat_map(|g| g.iter().skip(1)) {
        let root = &roots[p];
        let rel = p.strip_prefix(root).unwrap_or(p);
        let base = root.file_name().map(|n| n.to_os_string()).unwrap_or_else(|| "drive".into());
        let target = unique_path(&dest.join(base).join(rel), &mut taken);
        let res = target.parent().map_or(Ok(()), fs::create_dir_all).and_then(|_| move_file(p, &target));
        if let Err(e) = res {
            errors.push((p.clone(), e.to_string()));
            continue;
        }
        w.write_record([&*p.to_string_lossy(), &*target.to_string_lossy()])?;
        w.flush()?; // catatan harus ada walau proses terhenti di tengah
        moved += 1;
    }
    Ok((moved, errors))
}

pub fn write_report(groups: &[Vec<PathBuf>], path: &Path) -> io::Result<()> {
    let mut file = File::create(path)?;
    file.write_all(BOM)?;
    let mut w = csv::Writer::from_writer(file);
    w.write_record(["grup", "status", "path", "ukuran_byte"])?;
    for (i, g) in groups.iter().enumerate() {
        for (j, p) in g.iter().enumerate() {
            let size = fs::metadata(p).map(|m| m.len().to_string()).unwrap_or_default();
            let status = if j == 0 { "disimpan" } else { "duplikat" };
            w.write_record([&(i + 1).to_string(), status, &p.to_string_lossy(), &size])?;
        }
    }
    w.flush()
}

#[cfg(test)]
mod tests {
    use super::*;

    struct Fx {
        dir: tempfile::TempDir,
    }

    impl Fx {
        fn new() -> Self {
            Fx { dir: tempfile::tempdir().unwrap() }
        }
        fn root(&self) -> PathBuf {
            self.dir.path().to_path_buf()
        }
        fn make(&self, rel: &str, data: &[u8]) -> PathBuf {
            let p = rel.split('/').fold(self.root(), |p, s| p.join(s));
            fs::create_dir_all(p.parent().unwrap()).unwrap();
            fs::write(&p, data).unwrap();
            p
        }
        fn rel(&self, groups: &[Vec<PathBuf>]) -> Vec<Vec<String>> {
            let mut out: Vec<Vec<String>> = groups
                .iter()
                .map(|g| {
                    let mut v: Vec<String> = g
                        .iter()
                        .map(|p| p.strip_prefix(self.dir.path()).unwrap().to_string_lossy().replace('\\', "/"))
                        .collect();
                    v.sort();
                    v
                })
                .collect();
            out.sort();
            out
        }
    }

    fn find(files: &[(PathBuf, PathBuf, u64)], opts: Options) -> Vec<Vec<PathBuf>> {
        find_duplicates(files, opts, &|_, _, _| {}, &AtomicBool::new(false)).unwrap()
    }

    const HASH: Options = Options { by_name: false, by_ext: false, by_hash: true, ignore_copy_suffix: false };

    #[test]
    fn hash_finds_identical_content_across_folders() {
        let fx = Fx::new();
        fx.make("A/foto.jpg", b"isi-sama");
        fx.make("B/lain.jpg", b"isi-sama");
        fx.make("B/beda.jpg", b"isi-beda"); // ukuran sama, isi beda
        fx.make("kosong.jpg", b""); // 0 byte diabaikan
        let groups = find(&scan(&[fx.root()], &[]), HASH);
        assert_eq!(fx.rel(&groups), vec![vec!["A/foto.jpg", "B/lain.jpg"]]);
    }

    #[test]
    fn name_with_copy_suffix_and_extension() {
        let fx = Fx::new();
        fx.make("A/foto.jpg", b"1");
        fx.make("B/Foto (2).jpg", b"22");
        fx.make("C/foto - Copy.jpg", b"333");
        fx.make("C/foto.png", b"4444");
        let files = scan(&[fx.root()], &[]);
        let plain = find(&files, Options { by_name: true, ..Default::default() });
        let loose = find(&files, Options { by_name: true, by_ext: true, ignore_copy_suffix: true, by_hash: false });
        assert_eq!(fx.rel(&plain), vec![vec!["A/foto.jpg", "C/foto.png"]]);
        assert_eq!(loose.len(), 1);
        assert_eq!(loose[0].len(), 3);
        assert!(!loose[0].contains(&fx.root().join("C/foto.png")));
    }

    #[test]
    fn type_filter_and_temp_files() {
        let fx = Fx::new();
        fx.make("a.pdf", b"x");
        fx.make("b.PDF", b"x");
        fx.make("a.txt", b"x");
        fx.make(".pdf-tools-tmp.pdf", b"x");
        assert_eq!(scan(&[fx.root()], &["pdf"]).len(), 2);
    }

    #[test]
    fn move_keeps_first_and_logs() {
        let fx = Fx::new();
        let a = fx.make("src/A/foto.jpg", b"isi");
        let b = fx.make("src/B/foto.jpg", b"isi");
        File::options().write(true).open(&a).unwrap()
            .set_modified(SystemTime::UNIX_EPOCH + std::time::Duration::from_secs(1)).unwrap(); // a terlama
        let src = fx.root().join("src");
        let files = scan(&[src], &[]);
        let roots: HashMap<_, _> = files.iter().map(|(p, r, _)| (p.clone(), r.clone())).collect();
        let groups: Vec<_> = find(&files, HASH).iter().map(|g| order_group(g, KeepRule::Oldest).unwrap()).collect();
        let dest = fx.root().join("dup");

        let (moved, errors) = move_duplicates(&groups, &dest, &roots).unwrap();

        assert_eq!((moved, errors.len()), (1, 0));
        assert!(a.exists() && !b.exists());
        let new = dest.join("src").join("B").join("foto.jpg");
        assert!(new.exists());
        let log = fs::read(dest.join("daftar_pindahan.csv")).unwrap();
        assert!(log.starts_with(BOM));
        let mut r = csv::Reader::from_reader(&log[BOM.len()..]);
        let row = r.records().next().unwrap().unwrap();
        assert_eq!((&row[0], &row[1]), (&*b.to_string_lossy(), &*new.to_string_lossy()));
    }

    #[test]
    fn move_does_not_overwrite_and_report_lists_groups() {
        let fx = Fx::new();
        fx.make("src/A/x.bin", b"isi");
        fx.make("src/B/x.bin", b"isi");
        fx.make("dup/src/B/x.bin", b"sudah-ada");
        let src = fx.root().join("src");
        let files = scan(&[src], &[]);
        let roots: HashMap<_, _> = files.iter().map(|(p, r, _)| (p.clone(), r.clone())).collect();
        let groups = find(&files, HASH);
        move_duplicates(&groups, &fx.root().join("dup"), &roots).unwrap();
        assert!(fx.root().join("dup/src/B/x (2).bin").exists());
        assert_eq!(fs::read(fx.root().join("dup/src/B/x.bin")).unwrap(), b"sudah-ada");

        let report = fx.root().join("lap.csv");
        write_report(&[vec![fx.root().join("src/A/x.bin")]], &report).unwrap();
        let text = fs::read_to_string(&report).unwrap();
        assert!(text.starts_with('\u{feff}') && text.contains("1,disimpan,"));
    }

    #[test]
    fn cancel_during_hash() {
        let fx = Fx::new();
        fx.make("a.bin", b"x");
        fx.make("b.bin", b"x");
        let r = find_duplicates(&scan(&[fx.root()], &[]), HASH, &|_, _, _| {}, &AtomicBool::new(true));
        assert_eq!(r, Err(Error::Cancelled));
    }

    #[test]
    fn no_criteria_is_error() {
        let r = find_duplicates(&[], Options::default(), &|_, _, _| {}, &AtomicBool::new(false));
        assert_eq!(r, Err(Error::NoCriteria));
    }
}
