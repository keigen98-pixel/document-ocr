@echo off
setlocal
cd /d "%~dp0rust"

echo [1/2] Menjalankan tes...
cargo test --release || goto :error

echo [2/2] Membuat exe...
cargo build --release || goto :error

if not exist "..\dist" mkdir "..\dist"
copy /y "target\release\file-tools.exe" "..\dist\File-Tools-Rust.exe" >nul || goto :error
echo.
echo Selesai! Aplikasi ada di: dist\File-Tools-Rust.exe
exit /b 0

:error
echo.
echo BUILD GAGAL. Lihat pesan error di atas.
exit /b 1
