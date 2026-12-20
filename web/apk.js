/* Jarvis phone APK builder: builds a signed game APK on the phone, with no PC and no Android SDK.
   It puts the game page into the small game shell (web/arcade-data.js), gives the game its own
   app name and package name, then signs it with the Jarvis game key (APK Signature Scheme v2).
   This is the same job apk_builder.py does on a PC, written in plain JavaScript. */
(function () {
  "use strict";

  var BASE_PACKAGE = "com.freebuff.jarvis.arcade";
  var TEMPLATE_LABEL = "Jarvis Game";
  var GAME_ENTRY = "assets/game/index.html";

  // ------------------------------------------------------------ bytes and base64
  function u8(arr) { return arr instanceof Uint8Array ? arr : Uint8Array.from(arr); }
  function concat(list) {
    var len = 0, i;
    for (i = 0; i < list.length; i++) len += list[i].length;
    var out = new Uint8Array(len), pos = 0;
    for (i = 0; i < list.length; i++) { out.set(list[i], pos); pos += list[i].length; }
    return out;
  }
  function b64ToBytes(b64) {
    var bin = atob(b64), out = new Uint8Array(bin.length), i;
    for (i = 0; i < bin.length; i++) out[i] = bin.charCodeAt(i);
    return out;
  }
  function bytesToB64(bytes) {
    var bin = "", chunk = 0x8000, i;
    for (i = 0; i < bytes.length; i += chunk) bin += String.fromCharCode.apply(null, bytes.subarray(i, i + chunk));
    return btoa(bin);
  }
  function w16(v) { return [v & 255, (v >> 8) & 255]; }
  function w32(v) { return [v & 255, (v >> 8) & 255, (v >> 16) & 255, (v >>> 24) & 255]; }
  function rd16(d, o) { return d[o] | (d[o + 1] << 8); }
  function rd32(d, o) { return (d[o] | (d[o + 1] << 8) | (d[o + 2] << 16) | (d[o + 3] << 24)) >>> 0; }
  function ascii(s) { var out = new Uint8Array(s.length), i; for (i = 0; i < s.length; i++) out[i] = s.charCodeAt(i) & 127; return out; }
  function utf8Encode(s) {
    if (typeof TextEncoder !== "undefined") return new TextEncoder().encode(s);
    var bin = unescape(encodeURIComponent(s)), out = new Uint8Array(bin.length), i;
    for (i = 0; i < bin.length; i++) out[i] = bin.charCodeAt(i);
    return out;
  }
  function utf8Decode(b) {
    if (typeof TextDecoder !== "undefined") return new TextDecoder("utf-8").decode(b);
    return decodeURIComponent(escape(String.fromCharCode.apply(null, b)));
  }
  function utf16Encode(s) { var out = new Uint8Array(s.length * 2), i; for (i = 0; i < s.length; i++) { var c = s.charCodeAt(i); out[i * 2] = c & 255; out[i * 2 + 1] = c >> 8; } return out; }
  function utf16Decode(b) {
    if (typeof TextDecoder !== "undefined") return new TextDecoder("utf-16le").decode(b);
    var s = "", i; for (i = 0; i + 1 < b.length; i += 2) s += String.fromCharCode(b[i] | (b[i + 1] << 8));
    return s;
  }

  // ------------------------------------------------------------ SHA-256, SHA-1 and CRC32
  var K256 = [
    0x428a2f98, 0x71374491, 0xb5c0fbcf, 0xe9b5dba5, 0x3956c25b, 0x59f111f1, 0x923f82a4, 0xab1c5ed5,
    0xd807aa98, 0x12835b01, 0x243185be, 0x550c7dc3, 0x72be5d74, 0x80deb1fe, 0x9bdc06a7, 0xc19bf174,
    0xe49b69c1, 0xefbe4786, 0x0fc19dc6, 0x240ca1cc, 0x2de92c6f, 0x4a7484aa, 0x5cb0a9dc, 0x76f988da,
    0x983e5152, 0xa831c66d, 0xb00327c8, 0xbf597fc7, 0xc6e00bf3, 0xd5a79147, 0x06ca6351, 0x14292967,
    0x27b70a85, 0x2e1b2138, 0x4d2c6dfc, 0x53380d13, 0x650a7354, 0x766a0abb, 0x81c2c92e, 0x92722c85,
    0xa2bfe8a1, 0xa81a664b, 0xc24b8b70, 0xc76c51a3, 0xd192e819, 0xd6990624, 0xf40e3585, 0x106aa070,
    0x19a4c116, 0x1e376c08, 0x2748774c, 0x34b0bcb5, 0x391c0cb3, 0x4ed8aa4a, 0x5b9cca4f, 0x682e6ff3,
    0x748f82ee, 0x78a5636f, 0x84c87814, 0x8cc70208, 0x90befffa, 0xa4506ceb, 0xbef9a3f7, 0xc67178f2
  ];
  function sha256(data) {
    var h = [0x6a09e667, 0xbb67ae85, 0x3c6ef372, 0xa54ff53a, 0x510e527f, 0x9b05688c, 0x1f83d9ab, 0x5be0cd19];
    var len = data.length, total = ((len + 9 + 63) >> 6) << 6;
    var buf = new Uint8Array(total); buf.set(data); buf[len] = 0x80;
    var bits = len * 8;
    buf[total - 5] = Math.floor(bits / 0x100000000) & 255; buf[total - 4] = (bits >>> 24) & 255;
    buf[total - 3] = (bits >>> 16) & 255; buf[total - 2] = (bits >>> 8) & 255; buf[total - 1] = bits & 255;
    var w = new Int32Array(64), i, j;
    for (i = 0; i < total; i += 64) {
      for (j = 0; j < 16; j++) w[j] = (buf[i + j * 4] << 24) | (buf[i + j * 4 + 1] << 16) | (buf[i + j * 4 + 2] << 8) | buf[i + j * 4 + 3];
      for (j = 16; j < 64; j++) {
        var a0 = w[j - 15], s0 = ((a0 >>> 7) | (a0 << 25)) ^ ((a0 >>> 18) | (a0 << 14)) ^ (a0 >>> 3);
        var b0 = w[j - 2], s1 = ((b0 >>> 17) | (b0 << 15)) ^ ((b0 >>> 19) | (b0 << 13)) ^ (b0 >>> 10);
        w[j] = (w[j - 16] + s0 + w[j - 7] + s1) | 0;
      }
      var a = h[0], b = h[1], c = h[2], d = h[3], e = h[4], f = h[5], g = h[6], hh = h[7];
      for (j = 0; j < 64; j++) {
        var S1 = ((e >>> 6) | (e << 26)) ^ ((e >>> 11) | (e << 21)) ^ ((e >>> 25) | (e << 7));
        var ch = (e & f) ^ (~e & g);
        var t1 = (hh + S1 + ch + K256[j] + w[j]) | 0;
        var S0 = ((a >>> 2) | (a << 30)) ^ ((a >>> 13) | (a << 19)) ^ ((a >>> 22) | (a << 10));
        var maj = (a & b) ^ (a & c) ^ (b & c);
        var t2 = (S0 + maj) | 0;
        hh = g; g = f; f = e; e = (d + t1) | 0; d = c; c = b; b = a; a = (t1 + t2) | 0;
      }
      h[0] = (h[0] + a) | 0; h[1] = (h[1] + b) | 0; h[2] = (h[2] + c) | 0; h[3] = (h[3] + d) | 0;
      h[4] = (h[4] + e) | 0; h[5] = (h[5] + f) | 0; h[6] = (h[6] + g) | 0; h[7] = (h[7] + hh) | 0;
    }
    var out = new Uint8Array(32);
    for (i = 0; i < 8; i++) { out[i * 4] = (h[i] >>> 24) & 255; out[i * 4 + 1] = (h[i] >>> 16) & 255; out[i * 4 + 2] = (h[i] >>> 8) & 255; out[i * 4 + 3] = h[i] & 255; }
    return out;
  }
  function sha1(data) {
    var h = [0x67452301, 0xefcdab89, 0x98badcfe, 0x10325476, 0xc3d2e1f0];
    var len = data.length, total = ((len + 9 + 63) >> 6) << 6;
    var buf = new Uint8Array(total); buf.set(data); buf[len] = 0x80;
    var bits = len * 8;
    buf[total - 5] = Math.floor(bits / 0x100000000) & 255; buf[total - 4] = (bits >>> 24) & 255;
    buf[total - 3] = (bits >>> 16) & 255; buf[total - 2] = (bits >>> 8) & 255; buf[total - 1] = bits & 255;
    var w = new Int32Array(80), i, j;
    for (i = 0; i < total; i += 64) {
      for (j = 0; j < 16; j++) w[j] = (buf[i + j * 4] << 24) | (buf[i + j * 4 + 1] << 16) | (buf[i + j * 4 + 2] << 8) | buf[i + j * 4 + 3];
      for (j = 16; j < 80; j++) { var v = w[j - 3] ^ w[j - 8] ^ w[j - 14] ^ w[j - 16]; w[j] = (v << 1) | (v >>> 31); }
      var a = h[0], b = h[1], c = h[2], d = h[3], e = h[4];
      for (j = 0; j < 80; j++) {
        var f, k;
        if (j < 20) { f = (b & c) | (~b & d); k = 0x5a827999; }
        else if (j < 40) { f = b ^ c ^ d; k = 0x6ed9eba1; }
        else if (j < 60) { f = (b & c) | (b & d) | (c & d); k = 0x8f1bbcdc; }
        else { f = b ^ c ^ d; k = 0xca62c1d6; }
        var t = (((a << 5) | (a >>> 27)) + f + e + k + w[j]) | 0;
        e = d; d = c; c = (b << 30) | (b >>> 2); b = a; a = t;
      }
      h[0] = (h[0] + a) | 0; h[1] = (h[1] + b) | 0; h[2] = (h[2] + c) | 0; h[3] = (h[3] + d) | 0; h[4] = (h[4] + e) | 0;
    }
    var out = new Uint8Array(20);
    for (i = 0; i < 5; i++) { out[i * 4] = (h[i] >>> 24) & 255; out[i * 4 + 1] = (h[i] >>> 16) & 255; out[i * 4 + 2] = (h[i] >>> 8) & 255; out[i * 4 + 3] = h[i] & 255; }
    return out;
  }
  var CRC_TABLE = (function () {
    var t = [], n, k, c;
    for (n = 0; n < 256; n++) { c = n; for (k = 0; k < 8; k++) c = (c & 1) ? (0xedb88320 ^ (c >>> 1)) : (c >>> 1); t[n] = c >>> 0; }
    return t;
  })();
  function crc32(data) {
    var c = 0xffffffff, i;
    for (i = 0; i < data.length; i++) c = CRC_TABLE[(c ^ data[i]) & 255] ^ (c >>> 8);
    return (c ^ 0xffffffff) >>> 0;
  }
  function toHex(bytes) { var s = "", i; for (i = 0; i < bytes.length; i++) s += (bytes[i] < 16 ? "0" : "") + bytes[i].toString(16); return s; }

  // ------------------------------------------------------------ RSA and APK Signature Scheme v2
  function hexToBigInt(h) { return BigInt("0x" + h); }
  function bytesToBigInt(b) { return b.length ? BigInt("0x" + toHex(b)) : BigInt(0); }
  function bigIntToBytes(v, len) {
    var hex = v.toString(16); if (hex.length % 2) hex = "0" + hex; hex = hex.padStart(len * 2, "0");
    var out = new Uint8Array(len), i; for (i = 0; i < len; i++) out[i] = parseInt(hex.substr(i * 2, 2), 16);
    return out;
  }
  function modPow(base, exp, mod) {
    var r = BigInt(1); base = base % mod;
    while (exp > BigInt(0)) { if (exp & BigInt(1)) r = (r * base) % mod; base = (base * base) % mod; exp >>= BigInt(1); }
    return r;
  }
  function rsaSign(n, d, digest) {
    var k = (n.toString(16).length + 1) >> 1;
    var prefix = hexToBytes("3031300d060960864801650304020105000420");
    var t = concat([prefix, digest]);
    var em = new Uint8Array(k); em[1] = 1;
    var i; for (i = 2; i < k - t.length - 1; i++) em[i] = 0xff;
    em.set(t, k - t.length);
    return bigIntToBytes(modPow(bytesToBigInt(em), d, n), k);
  }
  function hexToBytes(h) { var out = new Uint8Array(h.length / 2), i; for (i = 0; i < out.length; i++) out[i] = parseInt(h.substr(i * 2, 2), 16); return out; }
  function lp(data) { return concat([u8(w32(data.length)), data]); }
  function chunkDigest(sections) {
    var chunkSize = 1024 * 1024, digests = [], s, i;
    for (s = 0; s < sections.length; s++) {
      var sec = sections[s], n = Math.max(1, Math.ceil(sec.length / chunkSize));
      for (i = 0; i < n; i++) {
        var c = sec.subarray(i * chunkSize, Math.min(sec.length, (i + 1) * chunkSize));
        var head = new Uint8Array(5); head[0] = 0xa5; head.set(u8(w32(c.length)), 1);
        digests.push(sha256(concat([head, c])));
      }
    }
    var list = new Uint8Array(5 + digests.length * 32); list[0] = 0x5a; list.set(u8(w32(digests.length)), 1);
    for (i = 0; i < digests.length; i++) list.set(digests[i], 5 + i * 32);
    return sha256(list);
  }
  function signV2(apk, n, d, certDer, pubDer) {
    var eocd = -1, i;
    for (i = apk.length - 22; i >= 0; i--) { if (apk[i] === 0x50 && apk[i + 1] === 0x4b && apk[i + 2] === 5 && apk[i + 3] === 6) { eocd = i; break; } }
    if (eocd < 0) throw new Error("Not a valid APK (no end of central directory).");
    var cdSize = rd32(apk, eocd + 12), cdOffset = rd32(apk, eocd + 16);
    var section1 = apk.subarray(0, cdOffset), section2 = apk.subarray(cdOffset, cdOffset + cdSize);
    var eocdBytes = apk.slice(eocd);

    var digest = chunkDigest([section1, section2, eocdBytes]);
    var signedDataInner = concat([lp(lp(concat([u8(w32(0x0103)), lp(digest)]))), lp(lp(certDer)), lp(new Uint8Array(0))]);
    var signature = rsaSign(n, d, sha256(signedDataInner));
    var signatures = lp(concat([u8(w32(0x0103)), lp(signature)]));
    var signerInner = concat([lp(signedDataInner), lp(signatures), lp(pubDer)]);
    var value = lp(lp(signerInner));
    // Each pair is: uint64 size (4 + value), uint32 id 0x7109871a, then the value.
    var pairs = concat([u8(w32(4 + value.length)), u8([0, 0, 0, 0]), u8([0x1a, 0x87, 0x09, 0x71]), value]);
    // The block has the size (pairs + 24 bytes) before and after the pairs, then the magic text.
    var block = concat([u8(w32(pairs.length + 24)), u8([0, 0, 0, 0]), pairs,
      u8(w32(pairs.length + 24)), u8([0, 0, 0, 0]), ascii("APK Sig Block 42")]);

    var eocd2 = eocdBytes.slice(0);
    var newCdOffset = cdOffset + block.length;
    eocd2[16] = newCdOffset & 255; eocd2[17] = (newCdOffset >>> 8) & 255; eocd2[18] = (newCdOffset >>> 16) & 255; eocd2[19] = (newCdOffset >>> 24) & 255;
    return concat([section1, block, section2, eocd2]);
  }

  // ------------------------------------------------------------ string pools (binary XML and resources)
  function readPool(data, off) {
    var ctype = rd16(data, off), hsize = rd16(data, off + 2), csize = rd32(data, off + 4);
    var count = rd32(data, off + 8), styleCount = rd32(data, off + 12), flags = rd32(data, off + 16);
    var stringsStart = rd32(data, off + 20), stylesStart = rd32(data, off + 24);
    if (ctype !== 1) throw new Error("String pool not found in APK.");
    var isUtf8 = !!(flags & 0x0100), strings = [], i;
    for (i = 0; i < count; i++) {
      var p = off + stringsStart + rd32(data, off + hsize + i * 4);
      if (isUtf8) {
        var n = data[p++];
        if (n & 0x80) { n = ((n & 0x7f) << 8) | data[p++]; }
        var bl = data[p++];
        if (bl & 0x80) { bl = ((bl & 0x7f) << 8) | data[p++]; }
        strings.push(utf8Decode(data.subarray(p, p + bl)));
      } else {
        var c = rd16(data, p); p += 2;
        if (c & 0x8000) { c = ((c & 0x7fff) << 16) | rd16(data, p); p += 2; }
        strings.push(utf16Decode(data.subarray(p, p + 2 * c)));
      }
    }
    var styleData = styleCount ? data.subarray(off + stylesStart, off + csize) : new Uint8Array(0);
    return { strings: strings, utf8: isUtf8, styleCount: styleCount, styleData: styleData, csize: csize };
  }
  function packPool(strings, isUtf8, styleCount, styleData) {
    function len8(v) { return v < 0x80 ? [v] : [0x80 | (v >> 8), v & 255]; }
    var offsets = [], parts = [], cur = 0, i, j;
    for (i = 0; i < strings.length; i++) {
      var text = strings[i], chunk;
      offsets.push(cur);
      if (isUtf8) {
        var body = utf8Encode(text);
        var chars = utf16Encode(text).length / 2;
        chunk = u8(len8(chars).concat(len8(body.length), Array.from(body), [0]));
      } else {
        var b2 = utf16Encode(text), n = b2.length / 2;
        var head = n > 0x7fff ? w16(0x8000 | (n >> 16)).concat(w16(n & 0xffff)) : w16(n);
        chunk = concat([u8(head), b2, new Uint8Array(2)]);
      }
      parts.push(chunk); cur += chunk.length;
    }
    var blob = concat(parts);
    var padLen = (4 - (blob.length % 4)) % 4;
    if (padLen) blob = concat([blob, new Uint8Array(padLen)]);
    var count = strings.length, headerSize = 28;
    var stringsStart = headerSize + 4 * count + 4 * styleCount;
    var stylesStart = styleCount ? stringsStart + blob.length : 0;
    var total = stringsStart + blob.length + (styleCount ? styleData.length : 0);
    var head = [];
    head = head.concat(w16(1), w16(headerSize), w32(total), w32(count), w32(styleCount), w32(isUtf8 ? 0x0100 : 0), w32(stringsStart), w32(stylesStart));
    for (j = 0; j < count; j++) head = head.concat(w32(offsets[j]));
    for (j = 0; j < styleCount; j++) head = head.concat(w32(0));
    return concat([u8(head), blob, styleCount ? styleData : new Uint8Array(0)]);
  }
  function patchManifest(data, pkg) {
    var ctype = rd16(data, 0), hsize = rd16(data, 2), total = rd32(data, 4);
    if (ctype !== 3) throw new Error("Not a binary Android manifest.");
    var pool = readPool(data, hsize), changed = false, i;
    for (i = 0; i < pool.strings.length; i++) {
      if (pool.strings[i] === BASE_PACKAGE) { pool.strings[i] = pkg; changed = true; }
      else if (pool.strings[i] === ".GameActivity") { pool.strings[i] = BASE_PACKAGE + ".GameActivity"; changed = true; }
    }
    if (!changed) throw new Error("The game shell template has an unexpected package name.");
    var newPool = packPool(pool.strings, pool.utf8, pool.styleCount, pool.styleData);
    var rest = data.subarray(hsize + pool.csize);
    return concat([u8([].concat(w16(ctype), w16(hsize), w32(hsize + newPool.length + data.length - hsize - pool.csize))), newPool, rest]);
  }
  function patchResources(data, pkg, label) {
    var rtype = rd16(data, 0), rhsize = rd16(data, 2), pkgCount = rd32(data, 8);
    if (rtype !== 2) throw new Error("Not a resources.arsc file.");
    var pool = readPool(data, rhsize), changed = false, i;
    for (i = 0; i < pool.strings.length; i++) {
      if (pool.strings[i] === TEMPLATE_LABEL) { pool.strings[i] = label; changed = true; }
      else if (pool.strings[i] === BASE_PACKAGE) { pool.strings[i] = pkg; changed = true; }
    }
    if (!changed) throw new Error("The game shell template has an unexpected app name.");
    var newPool = packPool(pool.strings, pool.utf8, pool.styleCount, pool.styleData);
    var rest = data.slice(rhsize + pool.csize);
    if (rest.length < 12 || rd16(rest, 0) !== 0x0200) throw new Error("Package table not found in resources.arsc.");
    var nameBytes = utf16Encode(pkg);
    if (nameBytes.length > 256) throw new Error("Package name is too long.");
    for (i = 0; i < 256; i++) rest[12 + i] = i < nameBytes.length ? nameBytes[i] : 0;
    return concat([u8([].concat(w16(rtype), w16(rhsize), w32(rhsize + newPool.length + rest.length), w32(pkgCount))), newPool, rest]);
  }

  // ------------------------------------------------------------ game name and package
  function gameLabel(name) {
    var text = String(name || "").replace(/[_\-]+/g, " ").trim();
    text = text.split(" ").map(function (w) { return w ? w.charAt(0).toUpperCase() + w.slice(1) : w; }).join(" ").trim();
    return text.slice(0, 48) || TEMPLATE_LABEL;
  }
  function gamePackage(name) {
    var raw = String(name || "game");
    var clean = raw.toLowerCase().replace(/[^a-z0-9]+/g, "_").replace(/^_+|_+$/g, "").slice(0, 24).replace(/^_+|_+$/g, "") || "game";
    if (!/[a-z]/.test(clean.charAt(0))) clean = "g" + clean;
    var digest = toHex(sha1(utf8Encode(raw))).slice(0, 6);
    return BASE_PACKAGE + "." + clean.slice(0, 24) + "_" + digest;
  }

  // ------------------------------------------------------------ zip writer (entries stored)
  function zipStore(entries) {
    var locals = [], centrals = [], offset = 0, i;
    var d = new Date();
    var time = ((d.getHours() & 31) << 11) | ((d.getMinutes() & 63) << 5) | ((d.getSeconds() >> 1) & 31);
    var date = (((d.getFullYear() - 1980) & 127) << 9) | (((d.getMonth() + 1) & 15) << 5) | (d.getDate() & 31);
    for (i = 0; i < entries.length; i++) {
      var e = entries[i], name = utf8Encode(e.name), data = e.data, crc = crc32(data), pad = 0;
      if (e.name === "resources.arsc") pad = (4 - ((offset + 30 + name.length) % 4)) % 4;
      var extra = new Uint8Array(pad);
      var lh = [].concat(w32(0x04034b50), w16(20), w16(0x0800), w16(0), w16(time), w16(date), w32(crc), w32(data.length), w32(data.length), w16(name.length), w16(pad));
      locals.push(u8(lh), name, extra, data);
      var ch = [].concat(w32(0x02014b50), w16(20), w16(20), w16(0x0800), w16(0), w16(time), w16(date), w32(crc), w32(data.length), w32(data.length), w16(name.length), w16(0), w16(0), w16(0), w16(0), w32(0), w32(offset));
      centrals.push(u8(ch), name);
      offset += 30 + name.length + pad + data.length;
    }
    var cd = concat(centrals);
    var eocd = u8([].concat(w32(0x06054b50), w16(0), w16(0), w16(entries.length), w16(entries.length), w32(cd.length), w32(offset), w16(0)));
    locals.push(cd, eocd);
    return concat(locals);
  }

  // ------------------------------------------------------------ build a game APK
  function data() {
    var d = (typeof window !== "undefined" && window.JARVIS_APK_DATA) || null;
    if (!d || !d.entries || !d.keyN || !d.keyD) throw new Error("The game APK builder data is missing.");
    return d;
  }
  function available() {
    try { data(); return true; } catch (e) { return false; }
  }
  /** Build a signed game APK. Returns a Uint8Array of APK bytes. */
  function build(html, title, gameName) {
    var d = data();
    var ident = String(gameName || title || "game");
    var label = String(title || gameLabel(ident));
    var pkg = gamePackage(ident);
    var page = utf8Encode(String(html || ""));
    var titleNeedle = utf8Encode("<title>__TITLE__</title>");
    var idx = indexOfBytes(page, titleNeedle);
    if (idx >= 0) {
      page = concat([page.subarray(0, idx), utf8Encode("<title>" + label.replace(/[<>&]/g, "") + "</title>"), page.subarray(idx + titleNeedle.length)]);
    }
    var entries = [], hasGame = false, i;
    for (i = 0; i < d.entries.length; i++) {
      var item = d.entries[i], bytes;
      if (item.name === GAME_ENTRY) { bytes = page; hasGame = true; }
      else if (item.name === "AndroidManifest.xml") bytes = patchManifest(b64ToBytes(item.b64), pkg);
      else if (item.name === "resources.arsc") bytes = patchResources(b64ToBytes(item.b64), pkg, label);
      else bytes = b64ToBytes(item.b64);
      entries.push({ name: item.name, data: bytes });
    }
    if (!hasGame) entries.push({ name: GAME_ENTRY, data: page });
    var zip = zipStore(entries);
    return signV2(zip, hexToBigInt(d.keyN), hexToBigInt(d.keyD), b64ToBytes(d.cert), b64ToBytes(d.pubkey));
  }
  function indexOfBytes(hay, needle) {
    var n = needle.length, i, j;
    for (i = 0; i + n <= hay.length; i++) {
      for (j = 0; j < n && hay[i + j] === needle[j]; j++) {}
      if (j === n) return i;
    }
    return -1;
  }

  var api = { available: available, build: build, gameLabel: gameLabel, gamePackage: gamePackage, bytesToB64: bytesToB64 };
  if (typeof window !== "undefined") window.JarvisApk = api;
  if (typeof module !== "undefined" && module.exports) module.exports = api;
})();
