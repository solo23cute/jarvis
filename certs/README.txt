Jarvis certificates and signing-key safety
==========================================

Public certificate files (.cer and .crt) are verification material. They do
not contain private signing keys.

IMPORTANT SECURITY NOTICE
- The legacy Windows PFX and Android signing keystore were present in a public
  repository. Treat those private keys as exposed and do not use them for new
  signing.
- The old self-signed Windows certificate must be replaced. New Windows
  release signing is performed only from the GitHub Actions secrets
  JARVIS_SIGNING_PFX_BASE64 and JARVIS_SIGNING_PFX_PASSWORD.
- Do not commit PFX files, Android keystores, PEM private keys, passwords, or
  API tokens. Keep replacement credentials in a password manager and the
  repository's protected Actions secrets.
- Existing APKs and EXEs may still carry the old signatures. Replacing the
  Android signing identity can prevent in-place updates over already-installed
  copies. Plan a user-data-preserving migration before publishing an APK signed
  with a replacement key.

The public certificate files currently in this folder are historical
verification material only. They do not restore trust in an exposed private
key.
