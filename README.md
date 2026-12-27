# File Tools Portable

Aplikasi gratis serbaguna untuk PDF, gambar, dan video, dengan tujuh tab:

- **OCR (PDF Searchable)** — mengubah PDF hasil scan (atau foto dokumen) menjadi PDF yang teksnya bisa dicari (Ctrl+F), diblok, dan dicopy.
- **Kompres PDF** — memperkecil ukuran PDF dengan 3 tingkat: Low, Medium, High.
- **Gabung PDF** — menggabungkan beberapa PDF (dan/atau gambar) menjadi satu PDF.
- **Kompres Gambar** — memperkecil banyak foto JPG/PNG/WebP/HEIC sekaligus, dengan pilihan menimpa file asli.
- **Ubah Format** — mengubah format banyak gambar sekaligus (mis. HEIC → JPG).
- **Kompres Video** — memperkecil video (MP4/MOV/MKV/AVI/...) menjadi MP4, 3 tingkat.
- **Cari Duplikat** — menemukan file kembar (isi sama, nama sama, dan/atau tipe sama) lalu memindahkannya ke satu folder.

Keunggulan:
- **100% offline**: dokumen tidak pernah di-upload ke mana pun.
- **Portabel**: tidak perlu install. Copy folder `File-Tools` ke flashdisk/laptop lain lalu jalankan `File-Tools.exe`.
- File asli tidak pernah ditimpa (kecuali Anda memilih **Timpa file asli** di tab Kompres PDF atau Kompres Gambar). Jika file hasil sudah ada, nama baru diberi akhiran `(2)`, `(3)`, dst.

## Cara Download & Menjalankan (Windows)
1. Buka halaman **[Releases](https://github.com/keigen98-pixel/document-ocr/releases/latest)**, lalu klik **`File-Tools-Portable.zip`** di bagian *Assets* untuk mengunduh
   (atau langsung: [download ZIP](https://github.com/keigen98-pixel/document-ocr/releases/latest/download/File-Tools-Portable.zip)).
2. Klik kanan file ZIP → **Extract All...** → pilih lokasi (mis. `D:\File-Tools`).
   Jangan jalankan langsung dari dalam ZIP, karena aplikasi butuh folder `tessdata` di sampingnya.
3. Buka folder hasil ekstrak, lalu klik dua kali **`File-Tools.exe`**.
4. Jika muncul peringatan **"Windows protected your PC"** (SmartScreen), klik **More info** → **Run anyway**. Peringatan ini muncul karena aplikasi tidak memiliki sertifikat tanda tangan digital, bukan karena virus.
5. Pilih tab **OCR** atau **Kompres PDF**, lalu ikuti langkah di bawah.

Tidak perlu install Python atau program lain. Untuk menghapus aplikasi, cukup hapus foldernya.

## Tab OCR (PDF Searchable)
1. Jalankan `File-Tools.exe` (tab OCR terbuka pertama).
2. Klik **Tambah File...** — pilih satu atau banyak PDF / gambar (JPG, PNG, TIFF, BMP, WEBP).
3. Pilih lokasi hasil (default: di samping file asli, dengan nama `namafile_OCR.pdf`).
4. Centang bahasa dokumen. Boleh lebih dari satu (mis. `ind` + `eng`).
5. Klik **Mulai OCR**. Setelah selesai, klik **Buka Folder Hasil**.

Tips:
- Bisa juga **drag file PDF ke ikon `File-Tools.exe`** — file langsung masuk daftar tab OCR.
- **DPI 300** cocok untuk sebagian besar dokumen. Pakai **400** untuk huruf kecil, **200** agar lebih cepat dan file lebih kecil.
- Opsi **"Lewati halaman yang sudah berisi teks"** membiarkan halaman yang sudah punya teks digital apa adanya.
- Opsi **"Putar otomatis halaman yang miring/terbalik"** memperbaiki halaman yang di-scan menyamping (90°/270°) atau terbalik (180°) sehingga hasilnya tegak dan teksnya terbaca. Deteksi memakai kata-kata umum bahasa Indonesia/Inggris, jadi paling andal untuk halaman berisi kalimat. Halaman tabel/kode yang miring, atau halaman berbahasa lain, dibiarkan apa adanya. Centang **Lewati file yang lebih kecil dari ... KB** agar file kecil tidak ikut dikompres (dicatat "dilewati" di log). Halaman yang miring butuh waktu proses beberapa detik lebih lama; halaman tegak tidak.

## Tab Kompres PDF
1. Buka tab **Kompres PDF**, klik **Tambah File...**, pilih satu atau banyak PDF.
2. Pilih tingkat kompresi:

| Tingkat | Yang dilakukan | Cocok untuk |
|---|---|---|
| **Low – ringan** | Kompresi tanpa mengubah kualitas (lossless) + merampingkan font | Arsip, dokumen yang akan dicetak |
| **Medium** | Gambar diturunkan ke 150 DPI (JPEG kualitas 75) | Email, arsip digital — tetap tajam di layar |
| **High – kuat** | Gambar diturunkan ke 96 DPI (JPEG kualitas 50) | Upload ke portal/WhatsApp — ukuran paling kecil, gambar agak lembut |

3. Klik **Mulai Kompres**. Hasilnya `namafile_kompres.pdf`, atau pilih **Timpa file asli** di Lokasi hasil untuk mengganti file aslinya (ada konfirmasi dulu); log menampilkan ukuran sebelum → sesudah dan persentase hemat. Centang **Lewati file yang lebih kecil dari ... KB** agar file kecil tidak ikut dikompres (dicatat "dilewati" di log).

Catatan:
- Teks (termasuk teks hasil OCR) tidak diubah, tetap bisa dicari dan dicopy.
- Jika PDF sudah optimal dan tidak bisa diperkecil lagi, file baru tidak dibuat (log memberi tahu).
- Gambar hitam-putih murni tidak diturunkan resolusinya agar teksnya tetap terbaca.
- Hasil kompresi paling besar didapat pada PDF hasil scan/berisi foto. PDF teks digital biasanya sudah kecil.

## Tab Gabung PDF
1. Buka tab **Gabung PDF**, klik **Tambah File...**, pilih minimal 2 file (PDF, atau gambar JPG/PNG/TIFF/...).
2. Atur urutan: pilih satu file di daftar, lalu klik **▲ Naik** / **▼ Turun**. Halaman hasil disusun sesuai urutan daftar.
3. Klik **Mulai Gabung**. Hasilnya `namafilepertama_gabungan.pdf`.

Catatan: PDF berpassword tidak bisa digabung. Daftar isi (bookmark) PDF asal tidak ikut terbawa.

## Tab Kompres Gambar
1. Buka tab **Kompres Gambar**, klik **Tambah File...** untuk memilih gambar, atau **Tambah Folder...** untuk mengambil semua JPG/PNG/WebP/HEIC di satu folder (termasuk subfolder). Tombol **Tambah Folder...** juga ada di tab lain.
2. Pilih lokasi hasil: di samping file asli (`namafile_kompres.jpg`), folder lain (susunan subfolder asal ikut dibuat ulang), atau **Timpa file asli** (ada konfirmasi dulu; tidak bisa dibatalkan).
3. Pilih tingkat: **Low** (kualitas 85), **Medium** (kualitas 75, maks 2560 px), **High** (kualitas 60, maks 1600 px). Format file tidak berubah.
4. Klik **Mulai Kompres**. Gambar yang tidak bisa diperkecil lagi dibiarkan apa adanya.

Catatan: metadata foto (EXIF, lokasi GPS) dibuang; orientasi foto tetap benar. PNG dikompres tanpa mengurangi kualitas (hanya diperkecil dimensinya di Medium/High).

Foto **HEIC** (iPhone/Samsung) tetap HEIC. Karena HEIC sudah hemat, tingkat **Low** sering tidak bisa memperkecilnya lagi; pakai Medium/High. Hanya gambar utama yang disimpan: data kedalaman (mode Portrait) dan data HDR dibuang.

## Tab Ubah Format
1. Buka tab **Ubah Format**. Di **Deteksi jenis**, biarkan semua tercentang untuk mengambil semua jenis gambar, atau sisakan jenis yang diinginkan saja (mis. hanya HEIC).
2. Klik **Tambah Folder...** (termasuk subfolder) atau **Tambah File...**. Centang hanya berlaku untuk file yang ditambahkan sesudahnya.
3. Pilih lokasi hasil: di samping file asli, folder lain (susunan subfolder ikut dibuat ulang), atau **Timpa file asli** (hasil disimpan dengan ekstensi baru, lalu file asli dihapus).
4. Pilih format tujuan: **JPG**, **PNG**, **WebP**, **HEIC**, **TIFF**, atau **BMP**, lalu klik **Mulai Ubah**.

Catatan: bisa membaca JPG, PNG, WebP, HEIC, AVIF, TIFF, BMP, dan GIF. Ukuran gambar (piksel) tetap. Berbeda dengan Kompres Gambar, metadata foto (tanggal, kamera, lokasi GPS) **ikut tersimpan**, kecuali ke BMP. Bagian transparan menjadi putih di JPG/BMP. GIF animasi dan TIFF multi-halaman ditolak agar isinya tidak hilang.

## Tab Kompres Video
1. Buka tab **Kompres Video**, klik **Tambah File...** atau **Tambah Folder...** (MP4, MOV, M4V, MKV, AVI, WMV, WebM, 3GP, MTS, FLV).
2. Pilih lokasi hasil: di samping file asli (`namafile_kompres.mp4`), folder lain, atau **Timpa file asli**. Saat menimpa video non-MP4 (mis. `.mov`), hasilnya disimpan sebagai `.mp4` lalu file `.mov` asli dihapus.
3. Pilih tingkat: **Low** (resolusi tetap), **Medium** (maks Full HD 1080p), **High** (maks HD 720p). Video potret tetap potret.
4. Klik **Mulai Kompres**. Progress per video tampil di bar atas; **Batal** menghentikan proses tanpa meninggalkan file setengah jadi.

Catatan: hasil selalu MP4 (video H.264 + audio AAC) agar bisa diputar di mana saja. Hanya track video dan audio pertama yang disimpan (subtitle/track audio tambahan dibuang). Video yang tidak bisa diperkecil lagi (mis. sudah HEVC/H.265 dari HP baru) dibiarkan apa adanya. Kompres video memakan waktu: kira-kira sepanjang durasi videonya atau lebih.

## Tab Cari Duplikat
1. Klik **Tambah Folder...** (boleh beberapa folder; subfolder ikut dicari).
2. Pilih kriteria duplikat:
   - **Isi file (hash)** — paling akurat: isi file benar-benar sama byte per byte, walau namanya beda. File dengan ukuran berbeda langsung dilewati agar cepat.
   - **Nama file** — nama sama (huruf besar/kecil diabaikan). Centang **Abaikan akhiran salinan** agar `foto (2).jpg` dan `foto - Copy.jpg` dianggap sama dengan `foto.jpg`.
   - **Ekstensi / tipe file** — ekstensi juga harus sama (`foto.jpg` ≠ `foto.png`).
   - Kriteria yang dicentang digabung (semua harus cocok). Minimal centang Isi file atau Nama file.
3. **Jenis file** membatasi pencarian (Gambar, PDF, Dokumen, Video, Audio, atau Semua). **File yang disimpan** menentukan file mana di tiap grup yang tetap di tempat: Terlama, Terbaru, atau Path terpendek.
4. Klik **Cari Duplikat**. Hasil tampil per grup; klik dua kali untuk membuka lokasi file.
5. **Simpan Laporan CSV...** untuk daftar lengkap, atau **Pindahkan Duplikat ke Folder...** untuk memindahkan file berstatus "duplikat". File **tidak dihapus**: dipindah dengan susunan folder asalnya, dan lokasi asal dicatat di `daftar_pindahan.csv` sehingga bisa dikembalikan. Setelah yakin, hapus sendiri folder tersebut.

Catatan: file 0 byte diabaikan. Mencari di Google Drive/OneDrive dengan kriteria hash akan mengunduh file yang belum tersimpan offline.

## Menambah bahasa OCR lain
1. Unduh file `<kode>.traineddata` dari https://github.com/tesseract-ocr/tessdata_fast
   (atau `tessdata_best` untuk akurasi lebih tinggi tapi lebih lambat).
2. Salin ke folder `tessdata` di samping `File-Tools.exe` (tombol **Tambah bahasa...** membuka folder ini).
3. Klik **Muat ulang** — bahasa baru langsung muncul.

Contoh kode: `ara` (Arab), `chi_sim` (Mandarin sederhana), `jpn` (Jepang), `kor` (Korea), `msa` (Melayu), `jav` (Jawa), `nld` (Belanda), `deu` (Jerman).

## Untuk developer
- `pdf_tools_app.py` — GUI Tkinter berbasis tab (`BatchTab` sebagai kerangka, `OCRTab`, `CompressTab`, `MergeTab`, `ImageTab`, `ConvertTab`, `VideoTab`, `DuplicateTab`).
- `ocr_engine.py` — mesin OCR (PyMuPDF + Tesseract bawaan MuPDF, hanya butuh folder `tessdata`).
- `pdf_compress.py` — kompres PDF 3 level.
- `pdf_merge.py` — gabung PDF/gambar.
- `image_compress.py` — kompres gambar JPG/PNG/WebP/HEIC.
- `image_convert.py` — ubah format gambar.
- `video_compress.py` — kompres video ke MP4 memakai ffmpeg dari paket `imageio-ffmpeg`.
- `duplicate_finder.py` — cari dan pindahkan file duplikat.
- `kembalikan_hasil.py` — skrip untuk menyusun ulang hasil kompres lama yang tercampur di satu folder.
- `pdf_common.py` — helper bersama: pesan error, buka file, simpan atomik.
- `build.bat` — membuat `dist\File-Tools\` dan `dist\File-Tools-Portable.zip`.
- Menjalankan tanpa build: `python pdf_tools_app.py` (setelah `pip install -r requirements.txt`).
- Menjalankan tes: `python -m unittest discover -s tests`.
