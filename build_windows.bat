@echo off
REM One-click Windows build. Run this in the jarvis folder on your PC (Python 3.10+ from python.org).
REM Result: dist\Jarvis.exe (the program) and dist\Jarvis-Setup.exe (the installer, if Inno Setup is installed).
REM If pyaudio fails to install, run: pip install pipwin && pipwin install pyaudio

python -m pip install --extra-index-url https://abetlen.github.io/llama-cpp-python/whl/cpu -r requirements.txt pyinstaller
if errorlevel 1 goto :fail

python -m PyInstaller --noconfirm --onefile --windowed --name Jarvis --add-data "web;web" --add-data "knowledge;knowledge" --add-data "android;android" --add-data "personas;personas" --collect-all llama_cpp --collect-all vosk --collect-all speech_recognition --collect-all pyttsx3 --collect-all pyautogui --collect-all comtypes --collect-all pynput --hidden-import pyaudio --hidden-import pynput.keyboard._win32 --hidden-import pynput.mouse._win32 --hidden-import PIL --hidden-import desktop_agent --hidden-import jarvis_vision --hidden-import free_brain --hidden-import offline_brain --hidden-import gui --collect-all webview --collect-all pythonnet --collect-all clr_loader --hidden-import app_window --hidden-import tkinter launcher.py
if errorlevel 1 goto :fail

set ISCC=
if exist "%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe" set "ISCC=%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe"
if exist "%ProgramFiles%\Inno Setup 6\ISCC.exe" set "ISCC=%ProgramFiles%\Inno Setup 6\ISCC.exe"
if defined ISCC (
  "%ISCC%" installer\jarvis.iss
  echo Installer built: dist\Jarvis-Setup.exe
) else (
  echo Inno Setup 6 is not installed, so no installer was built. Install it free from jrsoftware.org, then run this again.
)
echo Program built: dist\Jarvis.exe
goto :eof

:fail
echo Build failed. Copy the error above and send it to get help.
exit /b 1
