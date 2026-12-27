# File-Tools versi Rust — Roadmap

## Summary

**Tujuan:** File-Tools (sekarang Python + PyInstaller, folder 207 MB) dibuat ulang
dalam Rust menjadi **1 file `.exe`** untuk Windows yang ringan dan langsung terbuka.

**Prinsip:**
- Dikerjakan **bertahap**. Tiap fase menghasilkan exe yang bisa dipakai.
- Versi Python tetap jadi acuan perilaku dan tetap dipakai sampai fitur Rust setara.
- Fitur berisiko tinggi (OCR, kompres PDF) diuji dulu lewat *spike* sebelum port penuh.
- Perilaku aman dari versi Python dipertahankan: hasil hanya disimpan bila lebih kecil,
  tidak pernah menimpa file yang ada (`nama (2).ext`), duplikat dipindah (bukan dihapus).

**Teknologi:**

| Bagian | Library |
|---|---|
| GUI | `eframe`/`egui`, dialog file `rfd` |
| Duplikat | `walkdir`, `sha2`, `csv` |
| Gambar | `image` (baca), `mozjpeg` (JPEG), `oxipng` (PNG), `webp` (WebP), `fast_image_resize` |
| PDF (gabung/kompres/render) | `mupdf` crate 0.8 (MuPDF statis lewat MSBuild); kompres via FFI `pdf_rewrite_images` |
| OCR | Tesseract + Leptonica **bawaan MuPDF** (fitur `tesseract` crate `mupdf`), writer `pdfocr`; tessdata disisipkan ke exe |
| Video | ffmpeg disisipkan / ffmpeg minimal (keputusan di Fase 6) |

**Target ukuran exe:** ≤ 55 MB tanpa video, ≤ 75 MB dengan video. Perkiraan setelah Fase 5: ~30 MB.

**Struktur:** `rust/` (Cargo project) · `rust/src/main.rs` (GUI) · satu modul per fitur
(`duplicates.rs`, ...) · `build-rust.bat` (tes + build → `dist\File-Tools-Rust.exe`).

**Status (21-12-2026):** Fase 0, 1, 2 selesai; spike Fase 3 selesai (GO). `File-Tools-Rust.exe` = 1 file 13,8 MB,
langsung terbuka, CRT statis (tanpa VC++ Redistributable). 19 unit test lulus.
Renderer GUI memakai OpenGL (`glow`): RAM ~90–110 MB vs ~300 MB dengan `wgpu`.

**Hasil Fase 2 (8 foto nyata, level Medium):** semua file lebih kecil dari versi Python
(JPEG 25–33% lebih kecil berkat mozjpeg, PNG 4–17% lebih kecil berkat oxipng).
Batch paralel 3,3 detik vs Python 6,4 detik.

**Hasil spike Fase 3 — GO:** PDF scan 3 halaman (300 DPI, `ind+eng`) → PDF searchable
dalam **3,5 detik vs Python 5,6 detik** (masih 1 thread), output 1,36 MB vs 1,37 MB,
teks & ukuran halaman setara. Exe spike 14,7 MB (MuPDF + Tesseract + tessdata eng/ind)
hanya mengimpor DLL bawaan Windows → benar-benar 1 file.

## Ceklist per fase

### Fase 0 — Persiapan
- [x] Analisis kelayakan
- [x] Pasang toolchain Rust (MSVC)
- [x] Kerangka Cargo project + GUI tab kosong
- [x] `build-rust.bat` → `rust\target\release\file-tools.exe`

### Fase 1 — Cari Duplikat (Rust murni)
- [x] Scan folder (abaikan file 0 byte & file sementara `.pdf-tools-*`)
- [x] Filter jenis file (Gambar / PDF / Office / Video / Audio)
- [x] Kriteria: isi (SHA-256), nama, ekstensi, abaikan akhiran `(2)`, `- Copy`, `- Salinan`
- [x] Aturan file yang disimpan: Terlama / Terbaru / Path terpendek
- [x] Hash paralel di semua core + tombol Batal + progress
- [x] Pindahkan duplikat (struktur folder asal) + `daftar_pindahan.csv`
- [x] Simpan laporan CSV
- [x] Buka lokasi file di Explorer
- [x] Unit test setara `tests/test_duplicate_finder.py`
- [ ] Uji manual di folder nyata (bandingkan hasil dengan versi Python)

### Fase 2 — Kompres Gambar (Rust murni)
- [x] Level kompres sama dengan `image_compress.py` (kualitas 85/75/60, sisi maks –/2560/1600)
- [x] Putar sesuai EXIF lalu buang metadata; profil ICC dipertahankan (JPG/PNG)
- [x] PNG 16-bit diturunkan ke 8-bit (sama seperti Pillow)
- [x] Simpan hanya bila lebih kecil (atomik), akhiran `_kompres`, mode timpa + konfirmasi
- [x] Tab batch generik (`batch.rs`): file/folder, lokasi hasil + struktur subfolder,
      lewati file < N KB, log, Batal, Buka Folder Hasil — dipakai ulang fase berikutnya
- [x] Proses paralel; panic di satu file tidak menghentikan batch
- [x] Unit test setara `tests/test_image_compress.py` (+ WebP, + PNG 16-bit)
- [x] Bandingkan ukuran & waktu dengan versi Python pada foto nyata
- [ ] Uji klik GUI ujung-ke-ujung (Tambah Folder → Mulai Kompres) oleh pengguna

### Fase 3 — Spike OCR & MuPDF (go / no-go)
- [x] Build `mupdf` crate statis di Windows (MSVC) — lihat resep build di bawah
- [x] Tesseract + Leptonica: tidak perlu vcpkg, sudah ikut di solution MuPDF
- [x] Prototipe: 1 PDF scan → PDF searchable (bahasa `ind+eng`)
- [x] tessdata disisipkan (`include_bytes!`), diekstrak sekali ke `%LOCALAPPDATA%\File-Tools\tessdata`
- [x] Ukur ukuran exe & kecepatan vs versi Python
- [x] Cek FFI kompres PDF: `pdf_rewrite_images`, `pdf_image_rewriter_options`, BICUBIC, JPEG tersedia
- [x] **Keputusan: GO** — lanjut MuPDF + Tesseract bawaan

**Resep build MuPDF (wajib untuk Fase 4–5):**
- Prasyarat dev: VS 2026 BuildTools (toolset `v145`), LLVM (`winget install LLVM.LLVM`, untuk bindgen).
- `rust/.cargo/config.toml` → `[env]`: `_CL_ = "/MT"` (MuPDF default `/MD`, harus cocok dengan
  `crt-static`), `MUPDF_MSVC_PLATFORM_TOOLSET = "v145"`, `LIBCLANG_PATH = "C:\\Program Files\\LLVM\\bin"`.
- Vendor `mupdf` 0.8.0 ke `rust/vendor/mupdf` + `[patch.crates-io]`; ganti
  `align_of::<max_align_t>()` → `align_of::<u128>()` di `src/device/native.rs` (lihat P-14).
- OCR: `DocumentWriter::with_ocr(out, "compression=flate,resolution=300,ocr-language=ind+eng,ocr-datadir=…")`,
  lalu per halaman `begin_page(page.bounds())` → `page.run(&dev, &Matrix::IDENTITY)` → `end_page`.

### Fase 4 — Gabung & Kompres PDF
- [ ] Gabung PDF (urutan file, gambar ikut jadi halaman bila didukung versi Python)
- [ ] Kompres PDF 3 level (JPEG + subsample BICUBIC ke DPI target, gambar FAX tidak disentuh)
- [ ] Simpan atomik (file sementara → rename), hanya bila lebih kecil
- [ ] Unit test setara `tests/test_pdf_compress.py`, `tests/test_pdf_merge.py`

### Fase 5 — OCR penuh
- [ ] Render halaman → OCR → halaman PDF dengan lapisan teks
- [ ] Deteksi rotasi (port `_detect_rotation`, skor kata umum)
- [ ] Lewati halaman yang sudah punya teks (perilaku sama dengan Python)
- [ ] Pilihan bahasa & DPI, OCR paralel per halaman
- [ ] Unit test setara `tests/test_ocr_engine.py`

### Fase 6 — Kompres Video
- [ ] Keputusan sumber ffmpeg (lihat punchlist P-03)
- [ ] 3 level (crf 23/27/30, sisi maks 1920/1280, audio AAC)
- [ ] Progress dari output ffmpeg, Batal = hentikan proses
- [ ] Simpan hanya bila lebih kecil

### Fase 7 — Rilis
- [ ] Ikon & info versi exe
- [ ] README cara pakai versi Rust
- [ ] Uji di PC Windows bersih (tanpa Python/VC++ runtime)
- [ ] Bandingkan semua fitur dengan versi Python → pensiunkan PyInstaller

## Punchlist

Hal terbuka, risiko, dan keputusan yang masih harus diambil.

| ID | Item | Status |
|---|---|---|
| P-01 | ~~Build statis Tesseract + Leptonica~~ — terbukti lewat solution MuPDF (spike Fase 3). | Selesai |
| P-02 | `pdfocr` ada di crate (`with_ocr`). *Image rewriter* hanya ada sebagai FFI mentah `mupdf-sys`; fungsi MuPDF mentah melempar error via `longjmp`, jadi perlu pembungkus C kecil dengan `fz_try` (dikompilasi `cc`). | Terbuka (Fase 4) |
| P-03 | ffmpeg: full (+~100 MB) vs build minimal x264+AAC (~15 MB, perlu kompilasi) vs pakai ffmpeg yang sudah terpasang di PC pengguna. | Keputusan user |
| P-04 | Lisensi: MuPDF AGPL & x264 GPL (sama seperti sekarang). Aman untuk pemakaian sendiri/internal; perlu ditinjau bila dibagikan ke luar. | Catatan |
| P-05 | Antivirus/SmartScreen bisa curiga pada exe tak bertanda tangan. Pertimbangkan code signing saat rilis. | Terbuka (Fase 7) |
| P-06 | `kembalikan_hasil.py` (CLI pengembali hasil kompres) dan `cad/` tidak termasuk port. Tetap di Python kecuali diminta. | Di luar cakupan |
| P-07 | Font GUI: fitur `system_fonts` sudah aktif; belum diuji dengan nama file non-Latin (Arab/CJK). | Terbuka |
| P-08 | RAM ~110 MB saat idle, sebagian besar driver OpenGL. Bila perlu lebih kecil: coba renderer software / cek di GPU lain. | Catatan |
| P-09 | Tab Cari Duplikat versi Rust belum diuji manual dengan folder nyata; GUI belum dicek tampilannya selain jendela terbuka. | Terbuka (Fase 1) |
| P-11 | Kualitas JPEG: mozjpeg memakai tabel kuantisasi sendiri, jadi "kualitas 75" tidak identik secara visual dengan Pillow 75 (umumnya setara, file lebih kecil). Cek mata pada beberapa foto. | Terbuka (Fase 2) |
| P-12 | WebP: profil ICC tidak ikut disimpan (shortcut di `images.rs`); MPO/CMYK JPEG dikonversi jadi RGB biasa, profil ICC yang ruang warnanya tidak cocok dibuang. | Catatan |
| P-13 | Build release penuh (LTO) ~10 menit karena mozjpeg/libwebp/oxipng. Bila mengganggu: `lto = "thin"`. | Catatan |
| P-14 | Crate `mupdf` 0.8.0 gagal kompilasi di MSVC (`max_align_t` tidak ada). Di-vendor + patch 1 baris; laporkan ke upstream & hapus vendor bila sudah diperbaiki. | Terbuka |
| P-15 | Build MuPDF pertama kali ~5 menit; butuh LLVM + VS BuildTools di PC developer (bukan di PC pengguna). | Catatan |
| P-16 | tessdata (`eng`+`ind`, 5,2 MB) diekstrak ke `%LOCALAPPDATA%` saat OCR pertama. `osd.traineddata` (10,5 MB) tidak disisipkan karena versi Python juga tidak memakainya (rotasi pakai skor kata sendiri). | Catatan |
| P-17 | OCR paralel per halaman: konteks MuPDF per-thread, jadi tiap thread buka dokumen sendiri lalu hasil per halaman digabung (`pdf_graft_page`). Belum dicoba. | Terbuka (Fase 5) |
| P-10 | Dialog konfirmasi & pindah file berjalan di thread GUI (sama seperti versi Python); pindah ribuan file membuat jendela "Not Responding" sementara. | Catatan |
| P-18 | Hasil review kode (selesai): nama hasil dipesan berurutan sebelum proses paralel (dua `IMG_0001.JPG` dari folder berbeda tidak lagi saling menimpa); ICC JPEG kini ditulis bernomor mulai 1 (`write_icc_profile` mozjpeg 0.10 mulai 0 → ICC dianggap rusak); ICC CMYK tidak ditempel ke data RGB; daftar file & log hanya menggambar baris yang terlihat; salinan setengah jadi dihapus saat pindah antar-drive gagal; `jpeg-encoder` dihapus. | Selesai |
