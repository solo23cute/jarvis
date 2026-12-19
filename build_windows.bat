@echo off
REM Builds dist\Jarvis.exe on Windows. Needs Python 3.10+ from python.org.
REM If pyaudio fails to install, run: pip install pipwin && pipwin install pyaudio
python -m pip install -r requirements.txt pyinstaller
python -m PyInstaller --noconfirm --onefile --console --name Jarvis ^
  --add-data "web;web" --add-data "knowledge;knowledge" launcher.py
echo.
echo Done. Your program is dist\Jarvis.exe. Copy the whole dist folder anywhere you like.
