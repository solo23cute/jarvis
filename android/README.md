# Jarvis Android app

`dist/Jarvis.apk` is a small WebView app. It opens the Jarvis web app that runs on your PC, full screen.
Download it from the [latest GitHub Release](https://github.com/solo23cute/jarvis/releases/latest/download/Jarvis.apk), or use the copy in `dist/`.

## Install

1. Download `Jarvis.apk` from the release (or copy `dist/Jarvis.apk`) to your phone and open it. Allow installs from this source when Android asks.
2. Start Jarvis on your PC (`Jarvis.exe`, or `python server.py --lan`). It prints a link like
   `http://192.168.1.20:8765/?token=...`.
3. Open the Jarvis app. Type that link and tap **Connect**. The app saves the link for next time.
4. The phone and the PC must be on the same Wi-Fi. If the link does not load, check the PC firewall.

The app includes the same features as the web app: chat, the mic button for voice input, **My games**
(play and download), and **Drive PC** (start and stop desktop tasks; risky steps are still approved on the PC).

Notes:
- The APK is self-signed. Keep `android/jarvis-release.keystore` (password `jarvis123`) so future builds
  install as an update over the old app.
- Voice input uses the phone's browser speech recognition, which may send audio to Google.
- For HTTPS (needed only for Add to Home Screen in a browser, not for this app), use Tailscale as below.

## Rebuild the APK without Android Studio

You need JDK 17+, Android SDK command-line tools, `platforms;android-34`, `build-tools;34.0.0`, Pillow and zip:
```
export JAVA_HOME=/path/to/jdk-17
export ANDROID_HOME=/path/to/android-sdk
python3 -m pip install pillow
bash android/build_apk.sh        # builds dist/Jarvis.apk
```
The app source is in `android/app/src/main` (`MainActivity.java`, manifest, icons).

## Optional: Trusted Web Activity with HTTPS (Bubblewrap)

The original method uses a Chrome Trusted Web Activity and needs HTTPS from your PC (Tailscale, free):
```
tailscale cert your-pc.your-tailnet.ts.net
python server.py --lan --cert your-pc.your-tailnet.ts.net.crt --key your-pc.your-tailnet.ts.net.key
npm i -g @bubblewrap/cli
mkdir jarvis-android && cd jarvis-android
bubblewrap init --manifest=https://your-pc.your-tailnet.ts.net:8765/manifest.json
bubblewrap build
```
To hide the browser bar, create `web/assetlinks.json` with your package name and the SHA-256 fingerprint
Bubblewrap prints:
```json
[{
  "relation": ["delegate_permission/common.handle_all_urls"],
  "target": {
    "namespace": "android_app",
    "package_name": "com.yourname.jarvis",
    "sha256_cert_fingerprints": ["AA:BB:...your fingerprint..."]
  }
}]
```
