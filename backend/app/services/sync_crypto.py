"""
跨端端到端加密同步引擎（零第三方 C 依赖，与手机端纯 JS 100% 字节级互通）
算法：PBKDF2-HMAC-SHA256 (100,000 次迭代) 派生 64 字节密钥：
  - 前 32 字节：AES-256-CTR 加密密钥
  - 后 32 字节：HMAC-SHA256 完整性校验密钥（Encrypt-then-MAC）
"""
import base64
import hashlib
import hmac
import json
import secrets
import time
from typing import Any, Dict

# 标准 AES S-Box
_SBOX = [
    0x63,0x7c,0x77,0x7b,0xf2,0x6b,0x6f,0xc5,0x30,0x01,0x67,0x2b,0xfe,0xd7,0xab,0x76,
    0xca,0x82,0xc9,0x7d,0xfa,0x59,0x47,0xf0,0xad,0xd4,0xa2,0xaf,0x9c,0xa4,0x72,0xc0,
    0xb7,0xfd,0x93,0x26,0x36,0x3f,0xf7,0xcc,0x34,0xa5,0xe5,0xf1,0x71,0xd8,0x31,0x15,
    0x04,0xc7,0x23,0xc3,0x18,0x96,0x05,0x9a,0x07,0x12,0x80,0xe2,0xeb,0x27,0xb2,0x75,
    0x09,0x83,0x2c,0x1a,0x1b,0x6e,0x5a,0xa0,0x52,0x3b,0xd6,0xb3,0x29,0xe3,0x2f,0x84,
    0x53,0xd1,0x00,0xed,0x20,0xfc,0xb1,0x5b,0x6a,0xcb,0xbe,0x39,0x4a,0x4c,0x58,0xcf,
    0xd0,0xef,0xaa,0xfb,0x43,0x4d,0x33,0x85,0x45,0xf9,0x02,0x7f,0x50,0x3c,0x9f,0xa8,
    0x51,0xa3,0x40,0x8f,0x92,0x9d,0x38,0xf5,0xbc,0xb6,0xda,0x21,0x10,0xff,0xf3,0xd2,
    0xcd,0x0c,0x13,0xec,0x5f,0x97,0x44,0x17,0xc4,0xa7,0x7e,0x3d,0x64,0x5d,0x19,0x73,
    0x60,0x81,0x4f,0xdc,0x22,0x2a,0x90,0x88,0x46,0xee,0xb8,0x14,0xde,0x5e,0x0b,0xdb,
    0xe0,0x32,0x3a,0x0a,0x49,0x06,0x24,0x5c,0xc2,0xd3,0xac,0x62,0x91,0x95,0xe4,0x79,
    0xe7,0xc8,0x37,0x6d,0x8d,0xd5,0x4e,0xa9,0x6c,0x56,0xf4,0xea,0x65,0x7a,0xae,0x08,
    0xba,0x78,0x25,0x2e,0x1c,0xa6,0xb4,0xc6,0xe8,0xdd,0x74,0x1f,0x4b,0xbd,0x8b,0x8a,
    0x70,0x3e,0xb5,0x66,0x48,0x03,0xf6,0x0e,0x61,0x35,0x57,0xb9,0x86,0xc1,0x1d,0x9e,
    0xe1,0xf8,0x98,0x11,0x69,0xd9,0x8e,0x94,0x9b,0x1e,0x87,0xe9,0xce,0x55,0x28,0xdf,
    0x8c,0xa1,0x89,0x0d,0xbf,0xe6,0x42,0x68,0x41,0x99,0x2d,0x0f,0xb0,0x54,0xbb,0x16,
]

_RCON = [0x00, 0x01, 0x02, 0x04, 0x08, 0x10, 0x20, 0x40, 0x80, 0x1b, 0x36]


def _xtime(a: int) -> int:
    return ((a << 1) ^ 0x1B) & 0xFF if (a & 0x80) else (a << 1) & 0xFF


def _expand_key_256(key: bytes) -> list:
    assert len(key) == 32
    w = [list(key[i : i + 4]) for i in range(0, 32, 4)]
    for i in range(8, 60):
        temp = list(w[i - 1])
        if i % 8 == 0:
            temp = [_SBOX[temp[1]] ^ _RCON[i // 8], _SBOX[temp[2]], _SBOX[temp[3]], _SBOX[temp[0]]]
        elif i % 8 == 4:
            temp = [_SBOX[b] for b in temp]
        w.append([w[i - 8][j] ^ temp[j] for j in range(4)])
    # 15 round keys, each 16 bytes
    rounds = []
    for r in range(15):
        rk = []
        for c in range(4):
            rk.extend(w[r * 4 + c])
        rounds.append(rk)
    return rounds


def _aes256_encrypt_block(block16: bytes, round_keys: list) -> bytes:
    s = [block16[i] ^ round_keys[0][i] for i in range(16)]
    for r in range(1, 15):
        # SubBytes
        s = [_SBOX[b] for b in s]
        # ShiftRows (column-major state)
        s = [
            s[0], s[5], s[10], s[15],
            s[4], s[9], s[14], s[3],
            s[8], s[13], s[2], s[7],
            s[12], s[1], s[6], s[11],
        ]
        # MixColumns (all rounds except final round 14)
        if r < 14:
            for c in range(0, 16, 4):
                a0, a1, a2, a3 = s[c], s[c + 1], s[c + 2], s[c + 3]
                t = a0 ^ a1 ^ a2 ^ a3
                s[c] = a0 ^ t ^ _xtime(a0 ^ a1)
                s[c + 1] = a1 ^ t ^ _xtime(a1 ^ a2)
                s[c + 2] = a2 ^ t ^ _xtime(a2 ^ a3)
                s[c + 3] = a3 ^ t ^ _xtime(a3 ^ a0)
        rk = round_keys[r]
        for i in range(16):
            s[i] ^= rk[i]
    return bytes(s)


def _aes256_ctr_xor(data: bytes, key32: bytes, iv16: bytes) -> bytes:
    round_keys = _expand_key_256(key32)
    ctr = bytearray(iv16)
    out = bytearray(len(data))
    for offset in range(0, len(data), 16):
        ks = _aes256_encrypt_block(bytes(ctr), round_keys)
        chunk = data[offset : offset + 16]
        for j in range(len(chunk)):
            out[offset + j] = chunk[j] ^ ks[j]
        # Increment 128-bit big-endian counter
        for k in range(15, -1, -1):
            ctr[k] = (ctr[k] + 1) & 0xFF
            if ctr[k] != 0:
                break
    return bytes(out)


def _derive_keys(password: str, salt: bytes, iterations: int = 100_000):
    material = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, iterations, dklen=64)
    return material[:32], material[32:]


def encrypt_sync_package(payload: Dict[str, Any], password: str, source: str = "desktop") -> bytes:
    if len(password) < 4:
        raise ValueError("同步密码长度至少为 4 位")
    plaintext = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    salt = secrets.token_bytes(16)
    iv = secrets.token_bytes(16)
    enc_key, mac_key = _derive_keys(password, salt)
    ciphertext = _aes256_ctr_xor(plaintext, enc_key, iv)
    mac = hmac.new(mac_key, salt + iv + ciphertext, hashlib.sha256).hexdigest()

    envelope = {
        "magic": "WB_SYNC_V1",
        "alg": "PBKDF2-SHA256+AES256-CTR+HMAC-SHA256",
        "iterations": 100000,
        "source": source,
        "exported_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "salt": salt.hex(),
        "iv": iv.hex(),
        "mac": mac,
        "ciphertext": base64.b64encode(ciphertext).decode("ascii"),
    }
    return json.dumps(envelope, ensure_ascii=False, indent=2).encode("utf-8")


def decrypt_sync_package(raw_bytes: bytes, password: str) -> Dict[str, Any]:
    try:
        envelope = json.loads(raw_bytes.decode("utf-8"))
    except Exception:
        raise ValueError("文件格式无效，请选择正确的 .wbpkg 同步包")

    if envelope.get("magic") != "WB_SYNC_V1":
        raise ValueError("不支持的同步包版本，请确认文件来源")

    try:
        salt = bytes.fromhex(envelope["salt"])
        iv = bytes.fromhex(envelope["iv"])
        ciphertext = base64.b64decode(envelope["ciphertext"])
        expected_mac = envelope["mac"]
        iterations = int(envelope.get("iterations", 100000))
    except Exception:
        raise ValueError("同步包结构损坏")

    enc_key, mac_key = _derive_keys(password, salt, iterations=iterations)
    calc_mac = hmac.new(mac_key, salt + iv + ciphertext, hashlib.sha256).hexdigest()
    if not hmac.compare_digest(calc_mac, expected_mac):
        raise ValueError("同步密码不正确，或同步包文件已损坏")

    plaintext = _aes256_ctr_xor(ciphertext, enc_key, iv)
    try:
        data = json.loads(plaintext.decode("utf-8"))
    except Exception:
        raise ValueError("解密内容解析失败")
    return {"envelope": envelope, "payload": data}
