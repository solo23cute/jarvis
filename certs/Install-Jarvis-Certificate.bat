@echo off
cd /d "%~dp0"
echo Installing the Jarvis certificate for your Windows account...
certutil -user -addstore -f "Root" "Jarvis-CodeSigning.cer"
certutil -user -addstore -f "TrustedPublisher" "Jarvis-CodeSigning.cer"
echo.
echo Done. Jarvis.exe now shows "Jarvis by thatladybears" as its publisher.
pause
