//! Kompres gambar (JPG/PNG/WebP) dengan 3 level; format file tetap sama.
//! Port dari `image_compress.py`. Orientasi EXIF diterapkan ke piksel lalu metadata
//! dibuang (profil warna ICC dipertahankan untuk JPG/PNG). Hasil hanya ditulis bila
//! lebih kecil dari aslinya, sehingga mode timpa tidak pernah memperbesar file.

use crate::common::{atomic_write, describe_io_error, ext_of};
use image::{DynamicImage, ImageDecoder, ImageEncoder, ImageFormat, ImageReader};
use std::fs;
use std::io::Cursor;
use std::path::{Path, PathBuf};

pub const SUPPORTED_EXTS: &[&str] = &["jpg", "jpeg", "png", "webp"];

#[derive(Clone, Copy, PartialEq, Eq, Debug)]
pub enum Level {
    Low,
    Medium,
    High,
}

impl Level {
    pub const ALL: [Level; 3] = [Level::Low, Level::Medium, Level::High];

    pub fn label(self) -> &'static str {
        match self {
            Level::Low => "Low – ringan",
            Level::Medium => "Medium",
            Level::High => "High – kuat",
        }
    }

    pub fn description(self) -> &'static str {
        match self {
            Level::Low => "Kualitas 85, ukuran gambar tetap. Hampir tidak terlihat bedanya.",
            Level::Medium => "Kualitas 75, maksimal 2560 px. Cocok untuk email/dokumen.",
            Level::High => "Kualitas 60, maksimal 1600 px. Ukuran paling kecil, cocok untuk upload/WhatsApp.",
        }
    }

    /// (kualitas JPEG/WebP, sisi terpanjang maksimum). PNG selalu lossless.
    fn params(self) -> (u8, Option<u32>) {
        match self {
            Level::Low => (85, None),
            Level::Medium => (75, Some(2560)),
            Level::High => (60, Some(1600)),
        }
    }
}

#[derive(Debug, PartialEq)]
pub struct Outcome {
    pub original: u64,
    pub compressed: u64,
    /// None = hasil tidak lebih kecil, tidak ada file yang ditulis.
    pub output: Option<PathBuf>,
}

/// `foto.jpg` → `<folder>/foto_kompres.jpg`.
pub fn default_output_path(input: &Path, out_dir: Option<&Path>) -> PathBuf {
    let stem = input.file_stem().unwrap_or_default().to_string_lossy();
    let ext = input.extension().map(|e| format!(".{}", e.to_string_lossy())).unwrap_or_default();
    out_dir.unwrap_or(input.parent().unwrap_or(Path::new(""))).join(format!("{stem}_kompres{ext}"))
}

/// Tulis profil ICC sebagai segmen APP2. Pengganti `write_icc_profile` mozjpeg 0.10,
/// yang menomori segmen mulai 0 sehingga ICC-nya dianggap rusak oleh pembaca yang patuh
/// standar (nomor wajib mulai 1).
fn write_icc<W: std::io::Write>(c: &mut mozjpeg::compress::CompressStarted<W>, icc: &[u8]) {
    let chunks: Vec<_> = icc.chunks(65519).collect(); // 65533 maks isi marker - 14 byte header
    for (i, chunk) in chunks.iter().enumerate() {
        let mut buf = b"ICC_PROFILE\0".to_vec();
        buf.extend([i as u8 + 1, chunks.len() as u8]);
        buf.extend_from_slice(chunk);
        c.write_marker(mozjpeg::Marker::APP(2), &buf);
    }
}

fn encode_jpeg(img: &DynamicImage, quality: u8, icc: Option<&[u8]>) -> Result<Vec<u8>, String> {
    // JPEG tidak punya transparansi; 16-bit diturunkan ke 8-bit
    let (data, space) = match img {
        DynamicImage::ImageLuma8(g) => (g.as_raw().clone(), mozjpeg::ColorSpace::JCS_GRAYSCALE),
        _ => (img.to_rgb8().into_raw(), mozjpeg::ColorSpace::JCS_EXT_RGB),
    };
    let (w, h) = (img.width() as usize, img.height() as usize);
    // mozjpeg melempar panic bila libjpeg gagal; tangkap agar jadi error biasa
    std::panic::catch_unwind(move || -> std::io::Result<Vec<u8>> {
        let mut c = mozjpeg::Compress::new(space);
        c.set_size(w, h);
        c.set_quality(quality as f32);
        c.set_progressive_mode();
        c.set_optimize_coding(true);
        let mut started = c.start_compress(Vec::new())?;
        if let Some(icc) = icc {
            write_icc(&mut started, icc);
        }
        started.write_scanlines(&data)?;
        started.finish()
    })
    .map_err(|_| "Gagal mengompres JPEG.".to_string())?
    .map_err(|e| format!("Gagal mengompres JPEG: {e}"))
}

fn encode(img: &DynamicImage, fmt: ImageFormat, quality: u8, icc: Option<Vec<u8>>) -> Result<Vec<u8>, String> {
    let (w, h) = (img.width(), img.height());
    // Profil ICC hanya disimpan bila ruang warnanya (byte 16..20 header ICC) cocok dengan
    // data keluaran: JPEG CMYK didekode jadi RGB, abu-abu+alpha jadi RGB di JPEG.
    let gray = match fmt {
        ImageFormat::Jpeg => matches!(img, DynamicImage::ImageLuma8(_)),
        _ => matches!(img, DynamicImage::ImageLuma8(_) | DynamicImage::ImageLumaA8(_)),
    };
    let space: &[u8] = if gray { b"GRAY" } else { b"RGB " };
    let icc = icc.filter(|p| p.get(16..20) == Some(space));
    match fmt {
        ImageFormat::Jpeg => encode_jpeg(img, quality, icc.as_deref()),
        ImageFormat::Png => {
            // tulis cepat lalu optimasi lossless dengan oxipng (setara/lebih kecil dari Pillow optimize)
            let mut raw = Vec::new();
            let mut enc = image::codecs::png::PngEncoder::new(&mut raw);
            if let Some(icc) = icc {
                let _ = enc.set_icc_profile(icc); // tanpa ICC tetap boleh
            }
            enc.write_image(img.as_bytes(), w, h, img.color().into()).map_err(|e| format!("Gagal menyimpan PNG: {e}"))?;
            oxipng::optimize_from_memory(&raw, &oxipng::Options::from_preset(2)).map_err(|e| format!("Gagal mengompres PNG: {e}"))
        }
        _ => {
            // shortcut: profil ICC tidak ikut di WebP, upgrade bila foto WebP ber-ICC sering dipakai
            let mem = if img.color().has_alpha() {
                let rgba = img.to_rgba8();
                webp::Encoder::from_rgba(&rgba, w, h).encode(quality as f32)
            } else {
                let rgb = img.to_rgb8();
                webp::Encoder::from_rgb(&rgb, w, h).encode(quality as f32)
            };
            Ok(mem.to_vec())
        }
    }
}

/// Perkecil agar sisi terpanjang = `max` (rasio dipertahankan), Lanczos3 ber-SIMD.
fn shrink(img: &DynamicImage, max: u32) -> Result<DynamicImage, String> {
    let scale = max as f64 / img.width().max(img.height()) as f64;
    let size = |v: u32| ((v as f64 * scale).round() as u32).max(1);
    let mut dst = DynamicImage::new(size(img.width()), size(img.height()), img.color());
    let opts = fast_image_resize::ResizeOptions::new()
        .resize_alg(fast_image_resize::ResizeAlg::Convolution(fast_image_resize::FilterType::Lanczos3));
    fast_image_resize::Resizer::new().resize(img, &mut dst, &opts).map_err(|e| format!("Gagal mengubah ukuran gambar: {e}"))?;
    Ok(dst)
}

/// Kompres satu gambar. `output` boleh sama dengan `input` (timpa).
pub fn compress_image(input: &Path, output: &Path, level: Level) -> Result<Outcome, String> {
    if !input.is_file() {
        return Err("File tidak ditemukan (mungkin sudah dipindah atau dihapus).".into());
    }
    if !SUPPORTED_EXTS.contains(&ext_of(input).as_str()) {
        return Err("Format tidak didukung (hanya JPG, PNG, WebP).".into());
    }
    let (quality, max_side) = level.params();
    let bytes = fs::read(input).map_err(|e| describe_io_error(&e))?;
    let original = bytes.len() as u64;

    let corrupt = |_| "File rusak atau bukan gambar yang didukung.".to_string();
    // Format dibaca dari isi file, bukan ekstensi. MPO (JPEG multi-gambar dari
    // kamera/HP) terbaca sebagai JPEG: hanya gambar utama yang disimpan.
    let reader = ImageReader::new(Cursor::new(&bytes)).with_guessed_format().map_err(|e| corrupt(e.to_string()))?;
    let fmt = reader.format().ok_or_else(|| corrupt(String::new()))?;
    if !matches!(fmt, ImageFormat::Jpeg | ImageFormat::Png | ImageFormat::WebP) {
        return Err(format!("Isi file berformat {fmt:?}, bukan JPG/PNG/WebP."));
    }
    let mut decoder = reader.into_decoder().map_err(|e| corrupt(e.to_string()))?;
    let orientation = decoder.orientation().map_err(|e| corrupt(e.to_string()))?;
    let icc = decoder.icc_profile().ok().flatten();
    let mut img = DynamicImage::from_decoder(decoder).map_err(|e| corrupt(e.to_string()))?;
    img.apply_orientation(orientation);
    // 16-bit (mis. screenshot iPhone) → 8-bit, sama seperti Pillow di versi Python;
    // tanpa ini PNG 16-bit justru membengkak.
    img = match img {
        DynamicImage::ImageLuma8(_) | DynamicImage::ImageLumaA8(_) | DynamicImage::ImageRgb8(_) | DynamicImage::ImageRgba8(_) => img,
        DynamicImage::ImageLuma16(_) => DynamicImage::ImageLuma8(img.to_luma8()),
        DynamicImage::ImageLumaA16(_) => DynamicImage::ImageLumaA8(img.to_luma_alpha8()),
        _ if img.color().has_alpha() => DynamicImage::ImageRgba8(img.to_rgba8()),
        _ => DynamicImage::ImageRgb8(img.to_rgb8()),
    };

    if let Some(max) = max_side {
        if img.width().max(img.height()) > max {
            img = shrink(&img, max)?;
        }
    }
    let data = encode(&img, fmt, quality, icc)?;
    if data.len() as u64 >= original {
        return Ok(Outcome { original, compressed: original, output: None });
    }
    atomic_write(output, &data).map_err(|e| describe_io_error(&e))?;
    Ok(Outcome { original, compressed: data.len() as u64, output: Some(output.to_path_buf()) })
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::common::{find_files, TEMP_PREFIX};
    use image::{GenericImageView, Rgb, RgbImage, Rgba, RgbaImage};

    /// Noise bertekstur (diperbesar dari 300x200) agar file besar dan bisa dikompres.
    fn noise(w: u32, h: u32, alpha: bool) -> DynamicImage {
        let mut seed = 1u32;
        let mut next = || {
            seed = seed.wrapping_mul(1_103_515_245).wrapping_add(12345);
            (seed >> 16) as u8
        };
        let small = if alpha {
            DynamicImage::ImageRgba8(RgbaImage::from_fn(300, 200, |_, _| Rgba([next(), next(), next(), next()])))
        } else {
            DynamicImage::ImageRgb8(RgbImage::from_fn(300, 200, |_, _| Rgb([next(), next(), next()])))
        };
        small.resize_exact(w, h, image::imageops::FilterType::Triangle)
    }

    fn save_jpeg(img: &DynamicImage, path: &Path, quality: u8) {
        let mut out = Vec::new();
        image::codecs::jpeg::JpegEncoder::new_with_quality(&mut out, quality).encode_image(img).unwrap();
        fs::write(path, out).unwrap();
    }

    /// JPEG kualitas 100 dengan profil ICC / segmen EXIF (APP1) opsional.
    fn jpeg_fixture(data: &[u8], w: usize, h: usize, space: mozjpeg::ColorSpace, icc: Option<&[u8]>, exif: Option<&[u8]>) -> Vec<u8> {
        let mut c = mozjpeg::Compress::new(space);
        c.set_size(w, h);
        c.set_quality(100.0);
        let mut s = c.start_compress(Vec::new()).unwrap();
        if let Some(exif) = exif {
            s.write_marker(mozjpeg::Marker::APP(1), exif);
        }
        if let Some(icc) = icc {
            write_icc(&mut s, icc);
        }
        s.write_scanlines(data).unwrap();
        s.finish().unwrap()
    }

    /// Header ICC minimal (128 byte) dengan ruang warna `space`.
    fn fake_icc(space: &[u8; 4]) -> Vec<u8> {
        let mut p = vec![0u8; 128];
        p[3] = 128;
        p[12..16].copy_from_slice(b"mntr");
        p[16..20].copy_from_slice(space);
        p[20..24].copy_from_slice(b"XYZ ");
        p[36..40].copy_from_slice(b"acsp");
        p
    }

    fn has_icc(bytes: &[u8]) -> bool {
        bytes.windows(12).any(|w| w == b"ICC_PROFILE\0")
    }

    #[test]
    fn icc_kept_only_when_color_space_matches() {
        let dir = tempfile::tempdir().unwrap();
        // JPEG CMYK + profil CMYK → didekode jadi RGB, profil CMYK harus dibuang
        let cmyk = dir.path().join("cetak.jpg");
        let px: Vec<u8> = noise(800, 600, true).to_rgba8().into_raw();
        fs::write(&cmyk, jpeg_fixture(&px, 800, 600, mozjpeg::ColorSpace::JCS_CMYK, Some(&fake_icc(b"CMYK")), None)).unwrap();
        // JPEG RGB + profil RGB → profil tetap ikut
        let rgb = dir.path().join("foto.jpg");
        let px = noise(800, 600, false).to_rgb8().into_raw();
        fs::write(&rgb, jpeg_fixture(&px, 800, 600, mozjpeg::ColorSpace::JCS_EXT_RGB, Some(&fake_icc(b"RGB ")), None)).unwrap();

        for (src, keep) in [(&cmyk, false), (&rgb, true)] {
            assert!(has_icc(&fs::read(src).unwrap()));
            let r = compress_image(src, src, Level::Low).unwrap();
            assert!(r.output.is_some());
            assert_eq!(has_icc(&fs::read(src).unwrap()), keep, "{}", src.display());
        }
    }

    fn leftovers(dir: &Path) -> usize {
        fs::read_dir(dir).unwrap().filter(|e| e.as_ref().unwrap().file_name().to_string_lossy().starts_with(TEMP_PREFIX)).count()
    }

    #[test]
    fn jpeg_compressed_and_resized_to_new_file() {
        let dir = tempfile::tempdir().unwrap();
        let src = dir.path().join("foto.jpg");
        save_jpeg(&noise(3000, 2000, false), &src, 98);
        let out = default_output_path(&src, None);
        assert_eq!(out.file_name().unwrap(), "foto_kompres.jpg");

        let r = compress_image(&src, &out, Level::High).unwrap();

        assert_eq!(r.output.as_deref(), Some(out.as_path()));
        assert!(r.compressed < r.original);
        assert_eq!(fs::metadata(&out).unwrap().len(), r.compressed);
        let img = image::open(&out).unwrap();
        assert_eq!(img.width().max(img.height()), 1600);
        assert_eq!(image::guess_format(&fs::read(&out).unwrap()).unwrap(), ImageFormat::Jpeg);
        assert!(src.exists());
        assert_eq!(leftovers(dir.path()), 0);
    }

    #[test]
    fn overwrite_replaces_original_in_place() {
        let dir = tempfile::tempdir().unwrap();
        let src = dir.path().join("foto.jpg");
        save_jpeg(&noise(3000, 2000, false), &src, 98);
        let before = fs::metadata(&src).unwrap().len();

        let r = compress_image(&src, &src, Level::Medium).unwrap();

        assert_eq!(r.output.as_deref(), Some(src.as_path()));
        assert!(fs::metadata(&src).unwrap().len() < before);
        assert_eq!(fs::read_dir(dir.path()).unwrap().count(), 1);
    }

    #[test]
    fn not_smaller_leaves_file_untouched() {
        let dir = tempfile::tempdir().unwrap();
        let src = dir.path().join("kecil.jpg");
        // sudah optimal: hasil encoder yang sama pada kualitas yang sama
        let white = DynamicImage::ImageRgb8(RgbImage::from_pixel(50, 50, Rgb([255, 255, 255])));
        fs::write(&src, encode_jpeg(&white, 85, None).unwrap()).unwrap();
        let data = fs::read(&src).unwrap();

        let r = compress_image(&src, &src, Level::Low).unwrap();

        assert_eq!(r.output, None);
        assert_eq!(fs::read(&src).unwrap(), data);
    }

    #[test]
    fn png_keeps_transparency_and_format() {
        let dir = tempfile::tempdir().unwrap();
        let src = dir.path().join("logo.png");
        noise(2000, 2000, true).save(&src).unwrap();
        let out = dir.path().join("hasil.png");

        let r = compress_image(&src, &out, Level::High).unwrap();

        assert!(r.output.is_some());
        let img = image::open(&out).unwrap();
        assert_eq!((img.dimensions(), img.color().has_alpha()), ((1600, 1600), true));
    }

    #[test]
    fn png_16bit_reduced_to_8bit_and_shrinks() {
        let dir = tempfile::tempdir().unwrap();
        let src = dir.path().join("layar.png");
        DynamicImage::ImageRgb16(noise(1200, 2600, false).to_rgb16()).save(&src).unwrap();

        let r = compress_image(&src, &src, Level::Medium).unwrap();

        assert!(r.output.is_some());
        let img = image::open(&src).unwrap();
        assert_eq!((img.dimensions(), img.color()), ((1182, 2560), image::ColorType::Rgb8));
    }

    #[test]
    fn webp_stays_webp_and_shrinks() {
        let dir = tempfile::tempdir().unwrap();
        let src = dir.path().join("foto.webp");
        let rgb = noise(2000, 1000, false).to_rgb8();
        fs::write(&src, &*webp::Encoder::from_rgb(&rgb, 2000, 1000).encode(100.0)).unwrap();

        let r = compress_image(&src, &src, Level::High).unwrap();

        assert!(r.output.is_some());
        assert_eq!(image::guess_format(&fs::read(&src).unwrap()).unwrap(), ImageFormat::WebP);
        assert_eq!(image::open(&src).unwrap().dimensions(), (1600, 800));
    }

    #[test]
    fn exif_orientation_applied_and_stripped() {
        let dir = tempfile::tempdir().unwrap();
        let src = dir.path().join("hp.jpg");
        // TIFF little-endian, 1 entri IFD: Orientation (0x0112) = 6 → putar 90° saat ditampilkan
        let exif: &[u8] = b"Exif\0\0II\x2a\0\x08\0\0\0\x01\0\x12\x01\x03\0\x01\0\0\0\x06\0\0\0\0\0\0\0";
        let img = noise(400, 200, false).to_rgb8();
        fs::write(&src, jpeg_fixture(&img, 400, 200, mozjpeg::ColorSpace::JCS_EXT_RGB, None, Some(exif))).unwrap();

        compress_image(&src, &src, Level::Low).unwrap();

        let bytes = fs::read(&src).unwrap();
        assert_eq!(image::load_from_memory(&bytes).unwrap().dimensions(), (200, 400));
        assert!(!bytes.windows(6).any(|w| w == b"Exif\0\0"));
    }

    #[test]
    fn find_files_scans_subfolders_and_filters() {
        let dir = tempfile::tempdir().unwrap();
        fs::create_dir(dir.path().join("sub")).unwrap();
        for name in ["b.JPG", "a.png", "catatan.txt", "sub/c.webp", &format!("{TEMP_PREFIX}x.jpg")] {
            fs::write(dir.path().join(name), b"").unwrap();
        }
        let rel: Vec<_> = find_files(dir.path(), SUPPORTED_EXTS)
            .iter()
            .map(|p| p.strip_prefix(dir.path()).unwrap().to_string_lossy().replace('\\', "/"))
            .collect();
        assert_eq!(rel, ["a.png", "b.JPG", "sub/c.webp"]);
    }

    #[test]
    fn invalid_file_rejected() {
        let dir = tempfile::tempdir().unwrap();
        let bad = dir.path().join("rusak.jpg");
        fs::write(&bad, b"bukan gambar").unwrap();
        let out = dir.path().join("x.jpg");
        assert!(compress_image(&bad, &out, Level::Medium).unwrap_err().contains("rusak"));
        assert!(compress_image(&dir.path().join("tidak_ada.jpg"), &out, Level::Medium).unwrap_err().contains("tidak ditemukan"));
    }
}
