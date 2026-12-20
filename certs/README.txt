Jarvis certificates and how to verify downloads
===============================================

Jarvis uses its own certificates. They are self-signed, not from a paid public
certificate company. That means Windows and macOS do not trust them until you
install the certificate on your computer. After you trust it, Windows shows the
publisher as "Jarvis by thatladybears" instead of Unknown publisher.

Files:
- Jarvis-CodeSigning.cer / .crt : public certificate for the Windows Jarvis.exe signature.
  Subject: CN=Jarvis by thatladybears, O=ThatLadyBears, C=US
  SHA-256 fingerprint: CA:25:8A:DF:D7:EA:B9:DD:74:4B:93:74:53:C5:2E:B7:66:D3:29:3C:D8:09:D1:51:8D:5B:76:A5:63:23:17:E0
  Valid until: 17 December 2036.
- Jarvis-CodeSigning.pfx : the same certificate with its private key. It signs the
  Windows exe in the GitHub build. The password is public (jarvis-signing-2026)
  because this is a free, self-signed certificate, not a secret from a paid company.
  Do not use this key for banking or any other private signing.
- Jarvis-Android.cer / .crt : the public certificate inside Jarvis.apk (Android).
  SHA-256 fingerprint: 6C:59:EB:80:72:5F:40:D8:65:0C:91:AE:B4:3D:E1:2D:99:01:18:30:02:30:9D:B1:2B:BE:B0:73:B9:12:FB:7E
  Android uses it to check app updates. Keep this keystore safe for future updates.

Windows (to make the signature trusted on your PC):
1. Download Jarvis-CodeSigning.cer and Install-Jarvis-Certificate.bat into the same folder.
2. Double-click Install-Jarvis-Certificate.bat and tap Yes.
3. Right-click Jarvis.exe > Properties > Digital Signatures. It now shows Jarvis by thatladybears.

macOS:
- Apple Gatekeeper only removes the "unidentified developer" warning automatically for
  an Apple Developer ID certificate and Apple notarization, which need a paid Apple
  Developer account. A self-signed certificate cannot do that for downloaded files.
- You can still open Jarvis: right-click the Jarvis app > Open > Open.
- Trust-Jarvis-Certificate.command adds this certificate to your keychain if you want.

Android:
- Jarvis.apk is already signed with Jarvis-Android. Android checks the signature when
  you install and update. Android still shows "install unknown apps" for APK files
  from a browser; allow it for the browser or file manager you use.
- Google Play requires a Play Console account and review. This APK is not on Google Play.

iPhone and iPad:
- Apple does not allow this certificate or APK files on iOS. Use the Jarvis web app in
  Safari with Share > Add to Home Screen.
