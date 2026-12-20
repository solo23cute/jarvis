"""Make the Jarvis Mobile download QR code for the current APK version.

Reads the version from android/app/src/main/AndroidManifest.xml, writes
Jarvis-Mobile-QR.png and Jarvis-Mobile-QR.svg with the exact download link for
that version, and updates the version links in README.md.

Run: python make_qr.py
Needs: pip install segno
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
MANIFEST = ROOT / "android" / "app" / "src" / "main" / "AndroidManifest.xml"
README = ROOT / "README.md"
OWNER = "solo23cute"
REPO = "jarvis"


def version():
    text = MANIFEST.read_text(encoding="utf-8")
    match = re.search(r'android:versionName="([^"]+)"', text)
    if not match:
        raise SystemExit("Could not find android:versionName in AndroidManifest.xml")
    return match.group(1).strip()


def main():
    ver = version()
    apk_url = f"https://github.com/{OWNER}/{REPO}/releases/download/v{ver}/Jarvis.apk"
    # The QR code opens the release page so people can pick Windows, Mac or Android.
    url = f"https://github.com/{OWNER}/{REPO}/releases/latest"
    try:
        import segno
    except ImportError:
        raise SystemExit("Install segno first: pip install segno")
    qr = segno.make(url, error="h")
    png = ROOT / "Jarvis-Mobile-QR.png"
    svg = ROOT / "Jarvis-Mobile-QR.svg"
    qr.save(png, scale=20, border=4, dark="#0b1020", light="#ffffff")
    qr.save(svg, scale=20, border=4, dark="#0b1020", light="#ffffff")
    if README.exists():
        text = README.read_text(encoding="utf-8")
        text = re.sub(r"https://github\.com/[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+/releases/(?:latest/download|download/v[\d.]+)/Jarvis\.apk", apk_url, text)
        text = re.sub(r"opens the Jarvis release page with choices for Windows, Mac and Android \(v[\d.]+\)", f"opens the Jarvis release page with choices for Windows, Mac and Android (v{ver})", text)
        README.write_text(text, encoding="utf-8")
    print(f"Wrote {png.name} and {svg.name} for v{ver}: {url}")


if __name__ == "__main__":
    main()
