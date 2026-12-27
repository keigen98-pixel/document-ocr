@echo off
setlocal
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
    echo [1/4] Membuat virtual environment...
    python -m venv .venv || goto :error
)
echo [2/4] Menginstall dependensi...
".venv\Scripts\python.exe" -m pip install -q -r requirements.txt || goto :error

echo [3/4] Membuat aplikasi dengan PyInstaller...
".venv\Scripts\python.exe" -m PyInstaller --noconfirm --clean --onedir --windowed ^
    --name File-Tools --collect-all pymupdf --collect-all imageio_ffmpeg pdf_tools_app.py || goto :error

echo [4/4] Menyalin data bahasa dan membuat ZIP...
xcopy /e /i /y tessdata "dist\File-Tools\tessdata" >nul || goto :error
copy /y README.md "dist\File-Tools\README.md" >nul
powershell -NoProfile -Command "Compress-Archive -Path 'dist\File-Tools' -DestinationPath 'dist\File-Tools-Portable.zip' -Force" || goto :error

echo.
echo Selesai! Aplikasi ada di: dist\File-Tools\File-Tools.exe
echo ZIP portabel           : dist\File-Tools-Portable.zip
exit /b 0

:error
echo.
echo BUILD GAGAL. Lihat pesan error di atas.
exit /b 1
