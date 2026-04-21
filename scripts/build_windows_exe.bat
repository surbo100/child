@echo off
setlocal

REM Windows exe build helper for dedupe tools
REM Requirements:
REM   py -m pip install pyinstaller pillow

py -m PyInstaller --noconfirm --clean ^
  --name dedupe_images_cli ^
  --onefile ^
  scripts\dedupe_images.py
if errorlevel 1 goto :error

py -m PyInstaller --noconfirm --clean ^
  --name dedupe_images_gui ^
  --onefile --windowed ^
  --add-data "scripts\dedupe_images.py;." ^
  scripts\dedupe_images_gui.py
if errorlevel 1 goto :error

echo.
echo Build complete.
echo CLI: dist\dedupe_images_cli.exe
echo GUI: dist\dedupe_images_gui.exe
exit /b 0

:error
echo.
echo Build failed.
exit /b 1
