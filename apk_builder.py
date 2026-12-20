"""Build an installable Android game APK for a project's phone game (play/index.html).

No Android Studio, Gradle or SDK is needed on your PC: this takes the small game shell
(android/arcade-template.apk), puts the game page inside it, and signs the APK with the
Jarvis game key (APK Signature Scheme v2).
"""
import base64
import hashlib
import json
import struct
import zipfile
from pathlib import Path

from config import BASE_DIR

ANDROID_DIR = BASE_DIR / "android"
TEMPLATE = ANDROID_DIR / "arcade-template.apk"
KEY_FILE = ANDROID_DIR / "arcade-key.pem"
CERT_FILE = ANDROID_DIR / "arcade-cert.der"
GAME_ENTRY = "assets/game/index.html"


# ------------------------------------------------------------ tiny DER reader (for the RSA key and certificate)

def _tlv(data, i=0):
    tag = data[i]
    i += 1
    length = data[i]
    i += 1
    if length & 0x80:
        n = length & 0x7F
        length = int.from_bytes(data[i:i + n], "big")
        i += n
    return tag, data[i:i + length], i + length


def _children(data):
    items, i = [], 0
    while i < len(data):
        tag, body, i = _tlv(data, i)
        items.append((tag, body))
    return items


def load_key():
    """Read the RSA private key (PKCS#8 PEM) -> (n, e, d)."""
    text = KEY_FILE.read_text()
    body = "".join(line.strip() for line in text.splitlines() if not line.startswith("-----"))
    der = base64.b64decode(body)
    _, outer, _ = _tlv(der)                     # PrivateKeyInfo
    fields = _children(outer)
    octet = [body for tag, body in fields if tag == 0x04][0]
    _, rsa, _ = _tlv(octet)                     # RSAPrivateKey
    nums = [int.from_bytes(body, "big") for tag, body in _children(rsa) if tag == 0x02]
    return nums[1], nums[2], nums[3]            # n, e, d


def load_public_key_der():
    """SubjectPublicKeyInfo from the bundled certificate (DER)."""
    cert = CERT_FILE.read_bytes()
    _, cert_body, _ = _tlv(cert)                # content of Certificate SEQUENCE
    cert_fields = _children(cert_body)          # tbsCertificate, signatureAlgorithm, signatureValue
    tbs_tag, tbs = cert_fields[0]               # content of TBSCertificate
    items = _children(tbs)
    if items and items[0][0] == 0xA0:           # optional [0] version
        items = items[1:]
    _tag, spki = items[5]                       # serial, sigalg, issuer, validity, subject, subjectPublicKeyInfo
    # Re-wrap the SubjectPublicKeyInfo as a complete TLV.
    if len(spki) < 128:
        return bytes([0x30, len(spki)]) + spki
    return bytes([0x30, 0x82]) + len(spki).to_bytes(2, "big") + spki


def _rsa_sign(key, digest):
    n, _e, d = key
    k = (n.bit_length() + 7) // 8
    prefix = bytes.fromhex("3031300d060960864801650304020105000420")  # SHA-256 DigestInfo
    t = prefix + digest
    em = b"\x00\x01" + b"\xff" * (k - len(t) - 3) + b"\x00" + t
    return pow(int.from_bytes(em, "big"), d, n).to_bytes(k, "big")


# ------------------------------------------------------------ APK Signature Scheme v2 (pure Python)

def _lp(data):
    return struct.pack("<I", len(data)) + data


def _chunk_digest(*sections):
    chunk_size = 1024 * 1024
    chunk_digests = []
    for section in sections:
        chunks = [section[i:i + chunk_size] for i in range(0, len(section), chunk_size)] or [b""]
        chunk_digests.extend(hashlib.sha256(b"\xa5" + struct.pack("<I", len(c)) + c).digest() for c in chunks)
    return hashlib.sha256(b"\x5a" + struct.pack("<I", len(chunk_digests)) + b"".join(chunk_digests)).digest()


def _sign_v2(apk, key, cert_der, pubkey_der):
    eocd = apk.rfind(b"PK\x05\x06")
    if eocd < 0:
        raise ValueError("Not a valid APK (no end of central directory).")
    cd_size, cd_offset = struct.unpack_from("<II", apk, eocd + 12)
    section1 = apk[:cd_offset]
    section2 = apk[cd_offset:cd_offset + cd_size]
    eocd_bytes = bytearray(apk[eocd:])

    def make_block(eocd_section):
        digest = _chunk_digest(section1, section2, eocd_section)
        signed_data_inner = (_lp(_lp(struct.pack("<I", 0x0103) + _lp(digest))) +
                             _lp(_lp(cert_der)) + _lp(b""))
        signature = _rsa_sign(key, hashlib.sha256(signed_data_inner).digest())
        signatures = _lp(struct.pack("<I", 0x0103) + _lp(signature))
        signer_inner = _lp(signed_data_inner) + _lp(signatures) + _lp(pubkey_der)
        value = _lp(_lp(signer_inner))
        pairs = struct.pack("<QI", 4 + len(value), 0x7109871A) + value
        return (struct.pack("<Q", len(pairs) + 24) + pairs +
                struct.pack("<Q", len(pairs) + 24) + b"APK Sig Block 42")

    # The digest is computed with the end-of-central-directory record as it was before signing
    # (its central directory offset points at the start of the signing block).
    block = make_block(bytes(eocd_bytes))
    new_cd_offset = cd_offset + len(block)
    struct.pack_into("<I", eocd_bytes, 16, new_cd_offset)
    return section1 + block + section2 + bytes(eocd_bytes)


# ------------------------------------------------------------ build a game APK

def available():
    return TEMPLATE.exists() and KEY_FILE.exists() and CERT_FILE.exists()


def build_game_apk(play_html, out_path, title=""):
    """Wrap the game page in the Jarvis game shell and sign it. Returns the size in bytes."""
    if not available():
        raise FileNotFoundError("The game shell template is missing (android/arcade-template.apk).")
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    page = Path(play_html).read_bytes()
    if isinstance(title, str) and title:
        page = page.replace(b"<title>__TITLE__</title>", b"<title>" + title.encode("utf-8") + b"</title>")
    buf = __import__("io").BytesIO()
    with zipfile.ZipFile(TEMPLATE) as src, zipfile.ZipFile(buf, "w") as dst:
        names = src.namelist()
        for item in src.infolist():
            data = page if item.filename == GAME_ENTRY else src.read(item.filename)
            info = zipfile.ZipInfo(item.filename, date_time=item.date_time)
            info.compress_type = item.compress_type
            info.external_attr = item.external_attr
            dst.writestr(info, data)
        if GAME_ENTRY not in names:
            info = zipfile.ZipInfo(GAME_ENTRY, date_time=(2026, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            dst.writestr(info, page)
    signed = _sign_v2(buf.getvalue(), load_key(), CERT_FILE.read_bytes(), load_public_key_der())
    out_path.write_bytes(signed)
    return len(signed)


def game_info(project_dir):
    base = Path(project_dir)
    play = base / "play" / "index.html"
    if not play.exists():
        return None
    apk = base / "build" / f"{base.name}.apk"
    if not apk.exists() or apk.stat().st_mtime < play.stat().st_mtime:
        build_game_apk(play, apk, base.name)
    return apk


if __name__ == "__main__":
    import sys
    if len(sys.argv) < 3:
        print("Usage: python apk_builder.py <play/index.html> <out.apk> [title]")
        raise SystemExit(2)
    size = build_game_apk(sys.argv[1], sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else "")
    print(f"Built {sys.argv[2]} ({size} bytes)")
