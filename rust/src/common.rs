//! Helper bersama semua fitur (port dari `pdf_common.py`).

use std::collections::HashSet;
use std::fs;
use std::io::{self, Write};
use std::path::{Path, PathBuf};

pub const TEMP_PREFIX: &str = ".pdf-tools-"; // file sementara saat menyimpan hasil

/// Ukuran file gaya Indonesia: 12,4 MB / 830 KB.
pub fn format_size(n: u64) -> String {
    if n >= 1024 * 1024 {
        format!("{:.1} MB", n as f64 / (1024.0 * 1024.0)).replace('.', ",")
    } else {
        format!("{} KB", n.max(1024) / 1024)
    }
}

/// Tambahkan (2), (3), ... bila file sudah ada atau namanya sudah dipesan di `taken`
/// agar tidak menimpa. Nama terpilih ikut dicatat di `taken` (huruf kecil: nama file
/// Windows tidak peka besar-kecil), jadi file yang diproses paralel tidak bisa bentrok.
pub fn unique_path(path: &Path, taken: &mut HashSet<String>) -> PathBuf {
    let stem = path.file_stem().unwrap_or_default().to_string_lossy();
    let ext = path.extension().map(|e| format!(".{}", e.to_string_lossy())).unwrap_or_default();
    let chosen = std::iter::once(path.to_path_buf())
        .chain((2..).map(|n| path.with_file_name(format!("{stem} ({n}){ext}"))))
        .find(|p| !p.exists() && !taken.contains(&p.to_string_lossy().to_lowercase()))
        .unwrap();
    taken.insert(chosen.to_string_lossy().to_lowercase());
    chosen
}

pub fn ext_of(p: &Path) -> String {
    p.extension().map(|e| e.to_string_lossy().to_lowercase()).unwrap_or_default()
}

/// Semua file berekstensi `exts` di `folder` dan subfoldernya, urut nama.
pub fn find_files(folder: &Path, exts: &[&str]) -> Vec<PathBuf> {
    walkdir::WalkDir::new(folder)
        .sort_by(|a, b| a.file_name().to_ascii_lowercase().cmp(&b.file_name().to_ascii_lowercase()))
        .into_iter()
        .filter_map(Result::ok)
        .filter(|e| e.file_type().is_file())
        .filter(|e| !e.file_name().to_string_lossy().starts_with(TEMP_PREFIX))
        .filter(|e| exts.contains(&ext_of(e.path()).as_str()))
        .map(|e| e.into_path())
        .collect()
}

/// Ubah error IO menjadi pesan singkat berbahasa Indonesia untuk pengguna.
pub fn describe_io_error(e: &io::Error) -> String {
    match e.kind() {
        io::ErrorKind::PermissionDenied => {
            "Tidak bisa menyimpan hasil: file sedang dibuka program lain atau folder tidak bisa ditulis.".into()
        }
        io::ErrorKind::NotFound => "File atau folder tidak ditemukan.".into(),
        io::ErrorKind::StorageFull => "Ruang disk penuh.".into(),
        io::ErrorKind::OutOfMemory => "Memori tidak cukup.".into(),
        _ => format!("Kesalahan tak terduga: {e}"),
    }
}

/// Tulis `data` ke `output` tanpa pernah meninggalkan file setengah jadi:
/// tulis ke file sementara di folder tujuan, lalu ganti secara atomik.
pub fn atomic_write(output: &Path, data: &[u8]) -> io::Result<()> {
    let dir = output.parent().filter(|d| !d.as_os_str().is_empty()).unwrap_or(Path::new("."));
    fs::create_dir_all(dir)?;
    let mut tmp = tempfile::Builder::new().prefix(TEMP_PREFIX).tempfile_in(dir)?;
    tmp.write_all(data)?;
    tmp.persist(output).map_err(|e| e.error)?; // file sementara dihapus otomatis bila gagal
    Ok(())
}
