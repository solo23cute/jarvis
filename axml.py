"""Android binary XML (AXML) reader + DEX string table reader.

A faithful Python port of RemakeCraft's AxmlParser.kt and the DexStrings
reader from ApkBlueprintAnalyzer.kt (see docs/REENGINEER-RECRAFT.md).

This is a *minimal, original* reader for the AndroidManifest.xml format
inside an APK. It extracts only manifest-level facts (package, versions,
SDK levels, permissions, components, intent actions). It does not
decompile code, remove protections, or touch encrypted/DRM content.

The DEX reader reads only the string table of a .dex file — class names
and vocabulary signals. No bytecode is disassembled or reproduced.
"""
import struct

# ResChunk types / Res_value types used below.
_RES_XML_TYPE = 0x0003
_RES_STRING_POOL_TYPE = 0x0001
_RES_XML_START_ELEMENT_TYPE = 0x0102
_RES_XML_END_ELEMENT_TYPE = 0x0103

_TYPE_REFERENCE = 0x01
_TYPE_STRING = 0x03
_TYPE_INT_DEC = 0x10
_TYPE_INT_HEX = 0x11
_TYPE_INT_BOOLEAN = 0x12

_UTF8_FLAG = 0x100


def _u8(data, off):
    return data[off] & 0xFF


def _u16(data, off):
    return struct.unpack_from("<H", data, off)[0]


def _u32(data, off):
    """Unsigned 32-bit little-endian read."""
    return struct.unpack_from("<I", data, off)[0]


def _s32(value):
    """Reinterpret an unsigned 32-bit value as a signed int (Kotlin Int)."""
    return value - 0x100000000 if value >= 0x80000000 else value


class Attr:
    __slots__ = ("name", "value")

    def __init__(self, name, value):
        self.name = name
        self.value = value


class Element:
    __slots__ = ("name", "attrs", "children")

    def __init__(self, name, attrs):
        self.name = name
        self.attrs = attrs
        self.children = []

    def attr(self, name):
        for a in self.attrs:
            if a.name == name:
                return a.value
        return None

    def find_all(self, name, out=None):
        if out is None:
            out = []
        if self.name == name:
            out.append(self)
        for child in self.children:
            child.find_all(name, out)
        return out


def _pool_str(pool, idx):
    """String-pool lookup by signed index; -1 / out of range gives None."""
    if idx < 0 or idx >= len(pool):
        return None
    return pool[idx]


def _read_utf8(data, off):
    p = off
    # Skip the UTF-16 character-count length prefix (1 or 2 bytes).
    if _u8(data, p) & 0x80:
        p += 2
    else:
        p += 1
    length = _u8(data, p)
    if length & 0x80:
        length = ((length & 0x7F) << 8) | _u8(data, p + 1)
        p += 2
    else:
        p += 1
    if length < 0 or p + length > len(data):
        return ""
    return data[p:p + length].decode("utf-8", "replace")


def _read_utf16(data, off):
    length = _u16(data, off)
    p = off + 2
    if length & 0x8000:
        length = ((length & 0x7FFF) << 16) | _u16(data, p)
        p += 2
    if length < 0 or p + length * 2 > len(data):
        return ""
    return data[p:p + length * 2].decode("utf-16-le", "replace")


def _read_string_pool(data, off):
    count = _u32(data, off + 8)
    flags = _u32(data, off + 16)
    strings_start = _u32(data, off + 20)
    utf8 = (flags & _UTF8_FLAG) != 0
    out = []
    if count > 100000:
        return out
    for i in range(count):
        s_off = off + strings_start + _u32(data, off + 28 + i * 4)
        if s_off < 0 or s_off >= len(data):
            out.append("")
            continue
        out.append(_read_utf8(data, s_off) if utf8 else _read_utf16(data, s_off))
    return out


def parse_manifest(data):
    """Parse binary AndroidManifest.xml bytes.

    Returns the root Element (whose name should be "manifest"), or None
    when the bytes are not a binary XML manifest this reader understands.
    Mirrors AxmlParser.parseManifest, quirks included.
    """
    if len(data) < 8:
        return None
    if _u16(data, 0) != _RES_XML_TYPE:
        return None
    off = _u16(data, 2)  # header size, usually 8
    strings = []
    root = None
    stack = []
    while off + 8 <= len(data):
        chunk_type = _u16(data, off)
        size = _u32(data, off + 4)
        if size < 8 or off + size > len(data) + 8:
            break
        if chunk_type == _RES_STRING_POOL_TYPE:
            strings = _read_string_pool(data, off)
        elif chunk_type == _RES_XML_START_ELEMENT_TYPE:
            name_idx = _s32(_u32(data, off + 20))
            attr_start = _u16(data, off + 24)
            attr_size = _u16(data, off + 26)
            attr_count = _u16(data, off + 28)
            attrs = []
            a_off = off + 16 + attr_start
            for _i in range(attr_count):
                if a_off + 20 > len(data):
                    break
                a_name = _pool_str(strings, _s32(_u32(data, a_off + 4)))
                raw = _u32(data, a_off + 8)
                data_type = _u8(data, a_off + 8 + 7)
                raw_data = _u32(data, a_off + 16)
                if raw != 0xFFFFFFFF:  # rawValue index present (Kotlin: raw != -1)
                    value = _pool_str(strings, _s32(raw))
                elif data_type == _TYPE_STRING:
                    value = _pool_str(strings, _s32(raw_data))
                elif data_type == _TYPE_INT_DEC:
                    value = str(_s32(raw_data))
                elif data_type == _TYPE_INT_HEX:
                    value = "0x" + format(raw_data & 0xFFFFFFFF, "x")
                elif data_type == _TYPE_INT_BOOLEAN:
                    value = "true" if raw_data != 0 else "false"
                elif data_type == _TYPE_REFERENCE:
                    value = "@" + format(raw_data & 0xFFFFFFFF, "x")
                else:
                    value = str(_s32(raw_data))
                if a_name is not None:
                    attrs.append(Attr(a_name, value))
                a_off += attr_size
            el = Element(_pool_str(strings, name_idx) or "?", attrs)
            if not stack:
                if root is None:
                    root = el
            else:
                stack[-1].children.append(el)
            stack.append(el)
        elif chunk_type == _RES_XML_END_ELEMENT_TYPE:
            if stack:
                stack.pop()
        if size <= 0:
            break
        off += size
    return root


def read_dex_strings(dex, max_strings):
    """Read the string table of a DEX file. Strings only — no disassembly.

    Mirrors DexStrings.read from ApkBlueprintAnalyzer.kt.
    """
    if len(dex) < 0x70:
        return []

    def u32(off):
        return struct.unpack_from("<I", dex, off)[0]

    count = u32(0x38)
    ids_off = u32(0x3C)
    if count <= 0 or ids_off <= 0 or ids_off + count * 4 > len(dex):
        return []
    out = []
    for i in range(min(count, max_strings)):
        s_off = u32(ids_off + i * 4)
        if s_off <= 0 or s_off >= len(dex):
            continue
        p = s_off
        # Skip the uleb128 UTF-16 length, then MUTF-8 bytes until 0x00.
        shift = 0
        while p < len(dex) and shift < 35:
            b = dex[p] & 0xFF
            p += 1
            if b & 0x80 == 0:
                break
            shift += 7
        start = p
        while p < len(dex) and dex[p] != 0 and p - start < 4096:
            p += 1
        if p > start:
            try:
                out.append(dex[start:p].decode("utf-8"))
            except UnicodeDecodeError:
                out.append(dex[start:p].decode("utf-8", "replace"))
    return out
