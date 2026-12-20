"""Build an installable Android game APK for a project's phone game (play/index.html).

No Android Studio, Gradle or SDK is needed on your PC: this takes the small game shell
(android/arcade-template.apk), puts the game page inside it, and signs the APK with the
Jarvis game key (APK Signature Scheme v2).
"""
import base64
import hashlib
import json
import re
import struct
import zipfile
from pathlib import Path

from config import BASE_DIR

ANDROID_DIR = BASE_DIR / "android"
TEMPLATE = ANDROID_DIR / "arcade-template.apk"
KEY_FILE = ANDROID_DIR / "arcade-key.pem"
CERT_FILE = ANDROID_DIR / "arcade-cert.der"
GAME_ENTRY = "assets/game/index.html"
BASE_PACKAGE = "com.freebuff.jarvis.arcade"
TEMPLATE_LABEL = "Jarvis Game"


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


# ------------------------------------------------------------ per-game package and name
# The game shell is compiled once (android/arcade-template.apk). For each game we rewrite the
# package name in the binary files (AndroidManifest.xml and resources.arsc) and the app name in
# resources.arsc, so every game installs as its own app with its own package. No Android SDK is needed.

def game_label(name):
    """Turn a project name like 'space_runner' into an app name like 'Space Runner'."""
    text = re.sub(r"[_\-]+", " ", str(name or "")).strip()
    text = " ".join(w[:1].upper() + w[1:] if w else w for w in text.split(" "))
    text = text[:48].strip() or TEMPLATE_LABEL
    return text


def game_package(name):
    """Unique, valid Android package name for one game (stable for the same project name)."""
    raw = str(name or "game")
    clean = re.sub(r"[^a-z0-9]+", "_", raw.lower()).strip("_")[:24].strip("_") or "game"
    if not clean[0].isalpha():
        clean = "g" + clean
    digest = hashlib.sha1(raw.encode("utf-8")).hexdigest()[:6]
    return BASE_PACKAGE + "." + clean[:24] + "_" + digest


def _read_pool(data, off):
    """Read a ResStringPool chunk -> (strings, utf8, style_count, style_data, chunk_size)."""
    ctype, hsize, csize, count, style_count, flags, strings_start, styles_start = struct.unpack_from(
        "<HHIIIIII", data, off)
    if ctype != 0x0001:
        raise ValueError("String pool not found in APK.")
    utf8 = bool(flags & 0x0100)
    offsets = struct.unpack_from("<%dI" % count, data, off + hsize)
    strings = []
    for rel in offsets:
        p = off + strings_start + rel
        if utf8:
            n = data[p]; p += 1
            if n & 0x80:
                n = ((n & 0x7F) << 8) | data[p]; p += 1
            bl = data[p]; p += 1
            if bl & 0x80:
                bl = ((bl & 0x7F) << 8) | data[p]; p += 1
            strings.append(data[p:p + bl].decode("utf-8"))
        else:
            n = struct.unpack_from("<H", data, p)[0]; p += 2
            if n & 0x8000:
                n = ((n & 0x7FFF) << 16) | struct.unpack_from("<H", data, p)[0]; p += 2
            strings.append(data[p:p + 2 * n].decode("utf-16le"))
    style_data = data[off + styles_start: off + csize] if style_count else b""
    return strings, utf8, style_count, style_data, csize


def _pack_pool(strings, utf8, style_count=0, style_data=b""):
    """Build a ResStringPool chunk from strings (inverse of _read_pool)."""
    def len8(v):
        return bytes([v]) if v < 0x80 else bytes([0x80 | (v >> 8), v & 0xFF])

    offsets, chunks, cur = [], [], 0
    for text in strings:
        offsets.append(cur)
        if utf8:
            body = text.encode("utf-8")
            chars = len(text.encode("utf-16le")) // 2
            chunk = len8(chars) + len8(len(body)) + body + b"\x00"
        else:
            body = text.encode("utf-16le")
            n = len(body) // 2
            head = struct.pack("<HH", 0x8000 | (n >> 16), n & 0xFFFF) if n > 0x7FFF else struct.pack("<H", n)
            chunk = head + body + b"\x00\x00"
        chunks.append(chunk)
        cur += len(chunk)
    blob = b"".join(chunks)
    while len(blob) % 4:
        blob += b"\x00"
    count = len(strings)
    header_size = 28
    strings_start = header_size + 4 * count + 4 * style_count
    styles_start = strings_start + len(blob) if style_count else 0
    total = strings_start + len(blob) + (len(style_data) if style_count else 0)
    out = struct.pack("<HHIIIIII", 0x0001, header_size, total, count, style_count,
                      0x0100 if utf8 else 0, strings_start, styles_start)
    out += struct.pack("<%dI" % count, *offsets)
    if style_count:
        out += struct.pack("<%dI" % style_count, *([0] * style_count))
    out += blob
    if style_count:
        out += style_data
    return out


def _patch_manifest(data, package):
    """Give the binary AndroidManifest.xml a new package and a full activity class name."""
    ctype, hsize, total = struct.unpack_from("<HHI", data, 0)
    if ctype != 0x0003:
        raise ValueError("Not a binary Android manifest.")
    strings, utf8, sc, styles, size = _read_pool(data, hsize)
    changed = False
    for i, text in enumerate(strings):
        if text == BASE_PACKAGE:
            strings[i] = package; changed = True
        elif text == ".GameActivity":
            strings[i] = BASE_PACKAGE + ".GameActivity"; changed = True
    if not changed:
        raise ValueError("The game shell template has an unexpected package name.")
    pool = _pack_pool(strings, utf8, sc, styles)
    out = struct.pack("<HHI", ctype, hsize, hsize + len(pool) + len(data) - hsize - size) + pool + data[hsize + size:]
    return out


def _patch_resources(data, package, label):
    """Set the package name and the app name (app_name) in resources.arsc."""
    rtype, rhsize, rsize, pkg_count = struct.unpack_from("<HHII", data, 0)
    if rtype != 0x0002:
        raise ValueError("Not a resources.arsc file.")
    strings, utf8, sc, styles, size = _read_pool(data, rhsize)
    changed = False
    for i, text in enumerate(strings):
        if text == TEMPLATE_LABEL:
            strings[i] = label; changed = True
        elif text == BASE_PACKAGE:
            strings[i] = package; changed = True
    if not changed:
        raise ValueError("The game shell template has an unexpected app name.")
    pool = _pack_pool(strings, utf8, sc, styles)
    rest = data[rhsize + size:]
    # The package chunk follows the global string pool. Its name is 128 UTF-16 code units
    # after the 8-byte chunk header and the 4-byte package id.
    if len(rest) < 12 or struct.unpack_from("<H", rest, 0)[0] != 0x0200:
        raise ValueError("Package table not found in resources.arsc.")
    name_bytes = package.encode("utf-16le")
    if len(name_bytes) > 256:
        raise ValueError("Package name is too long.")
    rest = bytearray(rest)
    rest[12:12 + 256] = name_bytes + b"\x00" * (256 - len(name_bytes))
    out = struct.pack("<HHII", rtype, rhsize, rhsize + len(pool) + len(rest), pkg_count) + pool + bytes(rest)
    return out


# ------------------------------------------------------------ build a game APK

def available():
    return TEMPLATE.exists() and KEY_FILE.exists() and CERT_FILE.exists()


def build_game_apk(play_html, out_path, title="", game_name=""):
    """Wrap the game page in the Jarvis game shell with its own app name and package, then sign it.

    title is the app name shown on the phone (default: made from game_name).
    game_name (default: the output file name) gives the project its own package, so several
    games can stay installed side by side. Returns the size in bytes.
    """
    if not available():
        raise FileNotFoundError("The game shell template is missing (android/arcade-template.apk).")
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    ident = str(game_name or title or out_path.stem)
    label = str(title or game_label(ident))
    package = game_package(ident)
    page = Path(play_html).read_bytes()
    if isinstance(label, str) and label:
        page = page.replace(b"<title>__TITLE__</title>", b"<title>" + label.encode("utf-8") + b"</title>")
    buf = __import__("io").BytesIO()
    with zipfile.ZipFile(TEMPLATE) as src, zipfile.ZipFile(buf, "w") as dst:
        names = src.namelist()
        for item in src.infolist():
            if item.filename == GAME_ENTRY:
                data = page
            elif item.filename == "AndroidManifest.xml":
                data = _patch_manifest(src.read(item.filename), package)
            elif item.filename == "resources.arsc":
                data = _patch_resources(src.read(item.filename), package, label)
            else:
                data = src.read(item.filename)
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


def built_package(apk_path):
    """Read the package name from a built game APK (None when it cannot be read)."""
    try:
        with zipfile.ZipFile(apk_path) as z:
            data = z.read("AndroidManifest.xml")
        strings, _utf8, _sc, _st, _sz = _read_pool(data, struct.unpack_from("<H", data, 2)[0])
        # The manifest holds the app package and the full activity class name; skip the class name.
        marks = [t for t in strings if t.startswith(BASE_PACKAGE + ".") and not t.endswith(".GameActivity")]
        return marks[0] if marks else None
    except Exception:
        return None


def game_info(project_dir):
    base = Path(project_dir)
    play = base / "play" / "index.html"
    if not play.exists():
        return None
    apk = base / "build" / f"{base.name}.apk"
    title = game_label(base.name)
    stale = (not apk.exists() or apk.stat().st_mtime < play.stat().st_mtime
             or built_package(apk) != game_package(base.name))
    if stale:
        build_game_apk(play, apk, title, base.name)
    return apk


def phone_data(out_path=None):
    """Write web/arcade-data.js: the game shell, key and certificate as text for the phone app.

    The phone app uses this file to build game APKs by itself, with no PC and no Android SDK.
    """
    if not available():
        raise FileNotFoundError("The game shell template is missing (android/arcade-template.apk).")
    entries = []
    with zipfile.ZipFile(TEMPLATE) as z:
        for item in z.infolist():
            entries.append({"name": item.filename, "b64": base64.b64encode(z.read(item.filename)).decode("ascii")})
    n, _e, d = load_key()
    data = {
        "entries": entries,
        "keyN": format(n, "x"),
        "keyD": format(d, "x"),
        "cert": base64.b64encode(CERT_FILE.read_bytes()).decode("ascii"),
        "pubkey": base64.b64encode(load_public_key_der()).decode("ascii"),
    }
    target = Path(out_path) if out_path else Path(__file__).resolve().parent / "web" / "arcade-data.js"
    target.write_text("/* Game shell, signing key and certificate for building game APKs on the phone. */\n"
                      "window.JARVIS_APK_DATA = " + json.dumps(data) + ";\n")
    return target


if __name__ == "__main__":
    import sys
    if len(sys.argv) == 2 and sys.argv[1] == "--phone-data":
        print("Wrote " + str(phone_data()))
        raise SystemExit(0)
    if len(sys.argv) < 3:
        print("Usage: python apk_builder.py <play/index.html> <out.apk> [title]")
        print("       python apk_builder.py --phone-data")
        raise SystemExit(2)
    size = build_game_apk(sys.argv[1], sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else "",
                          sys.argv[4] if len(sys.argv) > 4 else "")
    print(f"Built {sys.argv[2]} ({size} bytes) as {game_package(sys.argv[4] if len(sys.argv) > 4 and sys.argv[4] else (sys.argv[3] if len(sys.argv) > 3 and sys.argv[3] else Path(sys.argv[2]).stem))}")
