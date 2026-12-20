"""Make the Jarvis app bundle for Mac (Jarvis-Mac.zip) with its own icon.

The bundle is a small Mac .app launcher that runs the Jarvis desktop window (or the
browser if tkinter is missing). It is not a signed native Mac binary: the first run
downloads the Jarvis source from GitHub and sets up a local Python folder.
Build output: mac/Jarvis.app and dist/Jarvis-Mac.zip (same bytes on every run).
"""
import plistlib
import re
import stat
import zipfile
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent
MANIFEST = ROOT / "android" / "app" / "src" / "main" / "AndroidManifest.xml"
ICON = ROOT / "web" / "icon.png"
APP = ROOT / "mac" / "Jarvis.app"
ZIP_PATH = ROOT / "dist" / "Jarvis-Mac.zip"
STAMP = (2026, 1, 1, 0, 0, 0)

LAUNCHER = """#!/bin/bash
# Jarvis for Mac. First run downloads Jarvis and sets up a Python folder in your Library.
APP_DIR="$HOME/Library/Application Support/Jarvis/app"
LOG="$HOME/Library/Logs/Jarvis.log"
mkdir -p "$HOME/Library/Logs" "$HOME/Library/Application Support/Jarvis"
exec >> "$LOG" 2>&1
note() { /usr/bin/osascript -e "display dialog \\"$1\\" buttons {\\"OK\\"} default button \\"OK\\"" >/dev/null 2>&1 || true; }
echo "---- Jarvis started $(date) ----"
if ! command -v python3 >/dev/null 2>&1; then
  note "Jarvis needs Python 3. Download it free from python.org/downloads, then open Jarvis again."
  /usr/bin/open "https://www.python.org/downloads/" >/dev/null 2>&1
  exit 1
fi
if [ ! -f "$APP_DIR/launcher.py" ]; then
  echo "Downloading Jarvis..."
  TMP="$(mktemp -d)"
  if command -v curl >/dev/null 2>&1; then
    curl -L --fail -o "$TMP/jarvis.zip" "https://github.com/solo23cute/jarvis/archive/refs/heads/main.zip"
  fi
  if [ -f "$TMP/jarvis.zip" ] && unzip -q "$TMP/jarvis.zip" -d "$TMP"; then
    mkdir -p "$APP_DIR"
    cp -R "$TMP"/jarvis-main/. "$APP_DIR"/
  else
    note "Jarvis could not download. Check your internet and open Jarvis again."
    exit 1
  fi
  rm -rf "$TMP"
fi
cd "$APP_DIR" || exit 1
if [ ! -x "$APP_DIR/.venv/bin/python" ]; then
  echo "Setting up Jarvis for the first time..."
  /usr/bin/osascript -e 'display notification "Setting up Jarvis. This can take a few minutes the first time." with title "Jarvis"' >/dev/null 2>&1 || true
  python3 -m venv "$APP_DIR/.venv" || { note "Jarvis could not make its Python folder. Install Python 3 from python.org and try again."; exit 1; }
  "$APP_DIR/.venv/bin/python" -m pip install --upgrade pip >> "$LOG" 2>&1
  "$APP_DIR/.venv/bin/python" -m pip install -r requirements.txt >> "$LOG" 2>&1 || true
fi
exec "$APP_DIR/.venv/bin/python" launcher.py
"""

README = """Jarvis for Mac
==============
1. Unzip this file. Open the Jarvis app. If macOS says it is from an unidentified
   developer, right-click (or Control-click) Jarvis, tap Open, then tap Open again.
2. The first time, Jarvis downloads its files from GitHub and sets up a Python
   folder. This needs internet and can take a few minutes.
3. Jarvis needs Python 3 (free from python.org/downloads). If it is missing,
   Jarvis shows a message and opens the Python download page.
4. Jarvis opens its own desktop window. If your Python has no window support,
   it opens the Jarvis web app in your browser instead.
5. The log file is at ~/Library/Logs/Jarvis.log.

Certificate: open Contents/Resources/Certificates and read README.txt. Apple only
removes the unidentified developer warning automatically for a paid Apple Developer
ID certificate and notarization. A self-signed certificate cannot do that. Open the app
with right-click > Open. You can run Trust-Jarvis-Certificate.command to trust our
certificate in your keychain.

This app is a launcher script, not a signed Apple binary. The Jarvis files are
free and open source (MIT). Everything works without an account or paid API.
"""


def version():
    text = MANIFEST.read_text(encoding="utf-8")
    match = re.search(r'android:versionName="([^"]+)"', text)
    return match.group(1).strip() if match else "0.0"


def _write(path, data, mode=0o644):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    try:
        path.chmod(mode)
    except OSError:
        pass


def main():
    ver = version()
    contents = APP / "Contents"
    icon = Image.open(ICON).convert("RGBA")
    icns = contents / "Resources" / "Jarvis.icns"
    icns.parent.mkdir(parents=True, exist_ok=True)
    icon.save(icns, format="ICNS", sizes=[(16, 16), (32, 32), (64, 64), (128, 128), (256, 256), (512, 512)])
    _write(contents / "MacOS" / "Jarvis", LAUNCHER.encode("utf-8"), 0o755)
    plist = {
        "CFBundleName": "Jarvis",
        "CFBundleDisplayName": "Jarvis",
        "CFBundleIdentifier": "com.thatladybears.jarvis",
        "CFBundleExecutable": "Jarvis",
        "CFBundlePackageType": "APPL",
        "CFBundleVersion": ver,
        "CFBundleShortVersionString": ver,
        "CFBundleIconFile": "Jarvis",
        "LSMinimumSystemVersion": "11.0",
        "NSHighResolutionCapable": True,
    }
    _write(contents / "Info.plist", plistlib.dumps(plist, fmt=plistlib.FMT_XML))
    _write(contents / "Resources" / "Read me first - Mac.txt", README.encode("utf-8"))

    ZIP_PATH.parent.mkdir(parents=True, exist_ok=True)
    entries = [
        "Jarvis.app/Contents/Info.plist",
        "Jarvis.app/Contents/MacOS/Jarvis",
        "Jarvis.app/Contents/Resources/Jarvis.icns",
        "Jarvis.app/Contents/Resources/Read me first - Mac.txt",
    ]
    extra = []
    cert_dir = ROOT / "certs"
    for name, mode in (("Jarvis-CodeSigning.crt", 0o644), ("Jarvis-CodeSigning.cer", 0o644),
                       ("Trust-Jarvis-Certificate.command", 0o755), ("README.txt", 0o644)):
        src = cert_dir / name
        if src.exists():
            rel = "Jarvis.app/Contents/Resources/Certificates/" + name
            dst = APP / "Contents" / "Resources" / "Certificates" / name
            dst.parent.mkdir(parents=True, exist_ok=True)
            dst.write_bytes(src.read_bytes())
            try:
                dst.chmod(mode)
            except OSError:
                pass
            extra.append((rel, mode))
    with zipfile.ZipFile(ZIP_PATH, "w", zipfile.ZIP_DEFLATED) as archive:
        for rel in entries + [name for name, _ in extra]:
            source = APP / rel[len("Jarvis.app/"):]
            data = source.read_bytes()
            mode = 0o755 if rel.endswith("MacOS/Jarvis") else dict(extra).get(rel, 0o644)
            info = zipfile.ZipInfo(rel, date_time=STAMP)
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = (mode | stat.S_IFREG) << 16
            archive.writestr(info, data)
    print(f"Wrote {ZIP_PATH.relative_to(ROOT)} for Jarvis {ver} ({ZIP_PATH.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
