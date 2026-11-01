# PDF Tools Portable

Aplikasi gratis serbaguna untuk PDF, dengan dua tab:

- **OCR (PDF Searchable)** — mengubah PDF hasil scan (atau foto dokumen) menjadi PDF yang teksnya bisa dicari (Ctrl+F), diblok, dan dicopy.
- **Kompres PDF** — memperkecil ukuran PDF dengan 3 tingkat: Low, Medium, High.

Keunggulan:
- **100% offline**: dokumen tidak pernah di-upload ke mana pun.
- **Portabel**: tidak perlu install. Copy folder `PDF-Tools` ke flashdisk/laptop lain lalu jalankan `PDF-Tools.exe`.
- File asli tidak pernah ditimpa. Jika file hasil sudah ada, nama baru diberi akhiran `(2)`, `(3)`, dst.

## Cara Download & Menjalankan (Windows)
1. Buka halaman **[Releases](https://github.com/keigen98-pixel/document-ocr/releases/latest)**, lalu klik **`PDF-Tools-Portable.zip`** di bagian *Assets* untuk mengunduh
   (atau langsung: [download ZIP](https://github.com/keigen98-pixel/document-ocr/releases/latest/download/PDF-Tools-Portable.zip)).
2. Klik kanan file ZIP → **Extract All...** → pilih lokasi (mis. `D:\PDF-Tools`).
   Jangan jalankan langsung dari dalam ZIP, karena aplikasi butuh folder `tessdata` di sampingnya.
3. Buka folder hasil ekstrak, lalu klik dua kali **`PDF-Tools.exe`**.
4. Jika muncul peringatan **"Windows protected your PC"** (SmartScreen), klik **More info** → **Run anyway**. Peringatan ini muncul karena aplikasi tidak memiliki sertifikat tanda tangan digital, bukan karena virus.
5. Pilih tab **OCR** atau **Kompres PDF**, lalu ikuti langkah di bawah.

Tidak perlu install Python atau program lain. Untuk menghapus aplikasi, cukup hapus foldernya.

## Tab OCR (PDF Searchable)
1. Jalankan `PDF-Tools.exe` (tab OCR terbuka pertama).
2. Klik **Tambah File...** — pilih satu atau banyak PDF / gambar (JPG, PNG, TIFF, BMP, WEBP).
3. Pilih lokasi hasil (default: di samping file asli, dengan nama `namafile_OCR.pdf`).
4. Centang bahasa dokumen. Boleh lebih dari satu (mis. `ind` + `eng`).
5. Klik **Mulai OCR**. Setelah selesai, klik **Buka Folder Hasil**.

Tips:
- Bisa juga **drag file PDF ke ikon `PDF-Tools.exe`** — file langsung masuk daftar tab OCR.
- **DPI 300** cocok untuk sebagian besar dokumen. Pakai **400** untuk huruf kecil, **200** agar lebih cepat dan file lebih kecil.
- Opsi **"Lewati halaman yang sudah berisi teks"** membiarkan halaman yang sudah punya teks digital apa adanya.
- Opsi **"Putar otomatis halaman yang miring/terbalik"** memperbaiki halaman yang di-scan menyamping (90°/270°) atau terbalik (180°) sehingga hasilnya tegak dan teksnya terbaca. Deteksi memakai kata-kata umum bahasa Indonesia/Inggris, jadi paling andal untuk halaman berisi kalimat. Halaman tabel/kode yang miring, atau halaman berbahasa lain, dibiarkan apa adanya. Halaman yang miring butuh waktu proses beberapa detik lebih lama; halaman tegak tidak.

## Tab Kompres PDF
1. Buka tab **Kompres PDF**, klik **Tambah File...**, pilih satu atau banyak PDF.
2. Pilih tingkat kompresi:

| Tingkat | Yang dilakukan | Cocok untuk |
|---|---|---|
| **Low – ringan** | Kompresi tanpa mengubah kualitas (lossless) + merampingkan font | Arsip, dokumen yang akan dicetak |
| **Medium** | Gambar diturunkan ke 150 DPI (JPEG kualitas 75) | Email, arsip digital — tetap tajam di layar |
| **High – kuat** | Gambar diturunkan ke 96 DPI (JPEG kualitas 50) | Upload ke portal/WhatsApp — ukuran paling kecil, gambar agak lembut |

3. Klik **Mulai Kompres**. Hasilnya `namafile_kompres.pdf`; log menampilkan ukuran sebelum → sesudah dan persentase hemat.

Catatan:
- Teks (termasuk teks hasil OCR) tidak diubah, tetap bisa dicari dan dicopy.
- Jika PDF sudah optimal dan tidak bisa diperkecil lagi, file baru tidak dibuat (log memberi tahu).
- Gambar hitam-putih murni tidak diturunkan resolusinya agar teksnya tetap terbaca.
- Hasil kompresi paling besar didapat pada PDF hasil scan/berisi foto. PDF teks digital biasanya sudah kecil.

## Menambah bahasa OCR lain
1. Unduh file `<kode>.traineddata` dari https://github.com/tesseract-ocr/tessdata_fast
   (atau `tessdata_best` untuk akurasi lebih tinggi tapi lebih lambat).
2. Salin ke folder `tessdata` di samping `PDF-Tools.exe` (tombol **Tambah bahasa...** membuka folder ini).
3. Klik **Muat ulang** — bahasa baru langsung muncul.

Contoh kode: `ara` (Arab), `chi_sim` (Mandarin sederhana), `jpn` (Jepang), `kor` (Korea), `msa` (Melayu), `jav` (Jawa), `nld` (Belanda), `deu` (Jerman).

## Untuk developer
- `pdf_tools_app.py` — GUI Tkinter berbasis tab (`BatchTab` sebagai kerangka, `OCRTab`, `CompressTab`).
- `ocr_engine.py` — mesin OCR (PyMuPDF + Tesseract bawaan MuPDF, hanya butuh folder `tessdata`).
- `pdf_compress.py` — kompres PDF 3 level.
- `pdf_common.py` — helper bersama: pesan error, buka file, simpan atomik.
- `build.bat` — membuat `dist\PDF-Tools\` dan `dist\PDF-Tools-Portable.zip`.
- Menjalankan tanpa build: `python pdf_tools_app.py` (setelah `pip install pymupdf`).
- Menjalankan tes: `python -m unittest discover -s tests`.
