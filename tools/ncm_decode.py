# -*- coding: utf-8 -*-
"""纯 Python 网易云 NCM 解密（AES-128-ECB + RC4 风格 key_box 流），不依赖第三方库。"""
import os
import struct


# ---------- AES-128 解密（仅解密方向） ----------
def _gmul(a, b):
    p = 0
    for _ in range(8):
        if b & 1:
            p ^= a
        hi = a & 0x80
        a = (a << 1) & 0xFF
        if hi:
            a ^= 0x1B
        b >>= 1
    return p


def _inv(a):
    if a == 0:
        return 0
    for b in range(1, 256):
        if _gmul(a, b) == 1:
            return b
    return 0


def _rotl8(x, n):
    return ((x << n) | (x >> (8 - n))) & 0xFF


def _make_sbox():
    sbox = [0] * 256
    for x in range(256):
        v = _inv(x)
        sbox[x] = (v ^ _rotl8(v, 1) ^ _rotl8(v, 2) ^ _rotl8(v, 3) ^ _rotl8(v, 4) ^ 0x63) & 0xFF
    return sbox


SBOX = _make_sbox()
INV_SBOX = [0] * 256
for _i, _v in enumerate(SBOX):
    INV_SBOX[_v] = _i

RCON = [0x01, 0x02, 0x04, 0x08, 0x10, 0x20, 0x40, 0x80, 0x1B, 0x36]


def _expand_key(key):
    w = [list(key[4 * i:4 * i + 4]) for i in range(4)]
    for i in range(4, 44):
        temp = list(w[i - 1])
        if i % 4 == 0:
            temp = temp[1:] + temp[:1]
            temp = [SBOX[b] for b in temp]
            temp[0] ^= RCON[i // 4 - 1]
        w.append([w[i - 4][j] ^ temp[j] for j in range(4)])
    return [sum(w[4 * r:4 * r + 4], []) for r in range(11)]


def aes128_decrypt_block(block, rk):
    state = list(block)
    for i in range(16):
        state[i] ^= rk[10][i]
    for rnd in range(9, 0, -1):
        # InvShiftRows（列主序：state[c*4+r]）
        s = state
        state = [s[0], s[13], s[10], s[7],
                 s[4], s[1], s[14], s[11],
                 s[8], s[5], s[2], s[15],
                 s[12], s[9], s[6], s[3]]
        state = [INV_SBOX[b] for b in state]
        state = [state[i] ^ rk[rnd][i] for i in range(16)]
        # InvMixColumns
        out = [0] * 16
        for c in range(4):
            a0, a1, a2, a3 = state[c * 4:c * 4 + 4]
            out[c * 4 + 0] = _gmul(a0, 14) ^ _gmul(a1, 11) ^ _gmul(a2, 13) ^ _gmul(a3, 9)
            out[c * 4 + 1] = _gmul(a0, 9) ^ _gmul(a1, 14) ^ _gmul(a2, 11) ^ _gmul(a3, 13)
            out[c * 4 + 2] = _gmul(a0, 13) ^ _gmul(a1, 9) ^ _gmul(a2, 14) ^ _gmul(a3, 11)
            out[c * 4 + 3] = _gmul(a0, 11) ^ _gmul(a1, 13) ^ _gmul(a2, 9) ^ _gmul(a3, 14)
        state = out
    s = state
    state = [s[0], s[13], s[10], s[7],
             s[4], s[1], s[14], s[11],
             s[8], s[5], s[2], s[15],
             s[12], s[9], s[6], s[3]]
    state = [INV_SBOX[b] for b in state]
    return bytes(state[i] ^ rk[0][i] for i in range(16))


def aes128_ecb_decrypt(key, data):
    rk = _expand_key(key)
    out = bytearray()
    for i in range(0, len(data), 16):
        out += aes128_decrypt_block(data[i:i + 16], rk)
    # PKCS7 unpad
    pad = out[-1]
    if 1 <= pad <= 16:
        out = out[:-pad]
    return bytes(out)


CORE_KEY = bytes.fromhex("687A4852416D736F356B496E62617857")


def _read_len(f):
    return struct.unpack("<I", f.read(4))[0]


def decrypt_ncm(path, out_path=None):
    with open(path, "rb") as f:
        if f.read(8) != b"CTENFDAM":
            raise ValueError("not an NCM file: " + path)
        f.read(2)
        key_len = _read_len(f)
        key_data = bytes(b ^ 0x64 for b in f.read(key_len))
        key = aes128_ecb_decrypt(CORE_KEY, key_data)
        assert key[:17] == b"neteasecloudmusic", "key decrypt failed"
        key = key[17:]
        meta_len = _read_len(f)
        if meta_len:
            meta = bytes(b ^ 0x63 for b in f.read(meta_len))
            if meta[:22] == b"163 key(Don't modify):":
                import base64
                import json
                try:
                    j = aes128_ecb_decrypt(
                        bytes.fromhex("2331346C6A6B5F215C5D2630553C2728"),
                        base64.b64decode(meta[22:]))
                    music = json.loads(j[6:].decode("utf-8"))
                    fmt = (music.get("format") or "").lower()
                except Exception:
                    fmt = ""
            else:
                fmt = ""
        else:
            fmt = ""
        f.read(4)                     # crc32
        f.read(5)                     # 5 字节无用填充（实测跳过）
        img_len = _read_len(f)
        f.read(img_len)               # cover image
        audio = f.read()

    # key_box 生成
    key_box = bytearray(range(256))
    c = 0
    last_byte = 0
    key_offset = 0
    klen = len(key)
    for i in range(256):
        swap = key_box[i]
        c = (swap + last_byte + key[key_offset]) & 0xFF
        key_offset += 1
        if key_offset >= klen:
            key_offset = 0
        key_box[i] = key_box[c]
        key_box[c] = swap
        last_byte = c

    out = bytearray(audio)
    for pos in range(0, len(out), 0x8000):
        chunk = out[pos:pos + 0x8000]
        n = len(chunk)
        for i in range(1, n + 1):
            j = i & 0xFF
            chunk[i - 1] ^= key_box[(key_box[j] + key_box[(key_box[j] + j) & 0xFF]) & 0xFF]
        out[pos:pos + n] = chunk
    out = bytes(out)

    # 判断真实格式
    ext = fmt or "mp3"
    if out[:4] == b"fLaC":
        ext = "flac"
    elif out[:3] == b"ID3":
        ext = "mp3"
    elif out[:2] == b"BM":
        ext = "bmp"
    if out_path is None:
        out_path = os.path.splitext(path)[0] + "." + ext
    else:
        out_path = os.path.splitext(out_path)[0] + "." + ext
    with open(out_path, "wb") as f:
        f.write(out)
    return out_path, ext, len(out)


if __name__ == "__main__":
    import sys
    if len(sys.argv) < 3:
        print("用法: python ncm_decode.py <输入目录或.ncm文件> <输出目录>")
        sys.exit(1)
    base, outdir = sys.argv[1], sys.argv[2]
    os.makedirs(outdir, exist_ok=True)
    if os.path.isfile(base):
        targets = [base]
    else:
        targets = [os.path.join(base, n) for n in sorted(os.listdir(base)) if n.lower().endswith(".ncm")]
    for src in targets:
        out_path = os.path.join(outdir, os.path.splitext(os.path.basename(src))[0] + ".out")
        try:
            p, ext, n = decrypt_ncm(src, out_path)
            print("OK", os.path.basename(p), ext, n, "bytes")
        except Exception as e:
            print("FAIL", os.path.basename(src), repr(e))
