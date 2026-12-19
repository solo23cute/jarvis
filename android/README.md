# Jarvis Android app

The Android app is a Trusted Web Activity: a full-screen Chrome window that loads your Jarvis web app
from your PC. The phone and PC must be on the same private network (use Tailscale), and the PC must serve
the web app over HTTPS with a certificate Chrome trusts.

## 1. Run Jarvis on the PC over HTTPS
Install Tailscale on the PC and phone (free for personal use), sign in to both, then:
```
tailscale cert your-pc.your-tailnet.ts.net
python server.py --lan --cert your-pc.your-tailnet.ts.net.crt --key your-pc.your-tailnet.ts.net.key
```
Open `https://your-pc.your-tailnet.ts.net:8765/manifest.json` on the phone to check it loads.

## 2. Build the APK (free tools)
You need Node.js 18+ and a JDK 17. Bubblewrap (Google's open-source tool) installs the Android SDK for you.
```
npm i -g @bubblewrap/cli
mkdir jarvis-android && cd jarvis-android
bubblewrap init --manifest=https://your-pc.your-tailnet.ts.net:8765/manifest.json
bubblewrap build
```
Answer the prompts with your own package name, such as `com.yourname.jarvis`. Bubblewrap creates an
`app-release-signed.apk` you can install on your phone, and it prints the SHA-256 fingerprint of your signing key.

## 3. Link the app to your PC (so Chrome opens it full screen)
Create `web/assetlinks.json` in the Jarvis folder, with your package name and fingerprint:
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
Restart `server.py`, then install the APK. The first time it opens, paste your Jarvis token when asked.

Notes:
- Voice input uses the phone's browser speech recognition, which may send audio to Google.
- Phone-initiated desktop control still needs approvals at the PC.
- Google Play publishing is optional and needs a paid developer account, which is not required for sideloading.
