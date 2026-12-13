# -*- coding: utf-8 -*-
"""SM2 asymmetric encryption/decryption (GM/T 0003-2012, C1C3C2 mode) compatible with sm-crypto."""

from __future__ import annotations

import base64
import hmac
import secrets
from typing import Optional, Tuple

from gmssl import sm2, sm3


class Sm2Error(ValueError):
    """Raised when SM2 key material or ciphertext is invalid."""


def generate_sm2_keypair() -> Tuple[str, str]:
    """Generate a valid SM2 (private_key_hex_64, public_key_hex_128_no_04) pair."""
    order = int(sm2.default_ecc_table["n"], 16)
    d = secrets.randbelow(order - 2) + 1
    private_key = f"{d:064x}"
    helper = sm2.CryptSM2(public_key="", private_key=private_key, mode=1)
    public_key = helper._kg(d, sm2.default_ecc_table["g"])
    if len(public_key) != 128:
        raise Sm2Error("生成 SM2 公钥失败")
    return private_key, public_key


def normalize_public_key_for_gmssl(public_key: str) -> str:
    key = (public_key or "").strip().lower()
    if key.startswith("04") and len(key) == 130:
        key = key[2:]
    if len(key) != 128 or not all(c in "0123456789abcdef" for c in key):
        raise Sm2Error("无效的 SM2 公钥格式")
    return key


def public_key_for_frontend(public_key: str) -> str:
    """Return uncompressed 130-char hex public key with '04' prefix for JS sm-crypto."""
    return "04" + normalize_public_key_for_gmssl(public_key)


class Sm2Cipher:
    """SM2 C1C3C2 cipher compatible with frontend `sm-crypto` (cipherMode = 1)."""

    def __init__(self, public_key: str, private_key: str) -> None:
        pub = normalize_public_key_for_gmssl(public_key)
        priv = (private_key or "").strip().lower()
        if len(priv) != 64 or not all(c in "0123456789abcdef" for c in priv):
            raise Sm2Error("无效的 SM2 私钥格式")
        self.public_key = pub
        self.private_key = priv
        # mode=1 => C1C3C2 (GM/T 0003-2012 standard, matches sm-crypto cipherMode=1)
        self._crypt = sm2.CryptSM2(public_key=pub, private_key=priv, mode=1)

    @property
    def frontend_public_key(self) -> str:
        return "04" + self.public_key

    def encrypt_hex(self, plaintext: str) -> str:
        """Encrypt UTF-8 plaintext and return C1C3C2 hex string (without 04 prefix)."""
        data = plaintext.encode("utf-8")
        last_exc: Optional[Exception] = None
        for _ in range(5):
            try:
                raw = self._crypt.encrypt(data)
                if raw:
                    return raw.hex()
            except TypeError as exc:
                # Work around rare gmssl 3.2.2 _kg intermediate None bug on random k
                last_exc = exc
        raise Sm2Error(f"SM2 加密失败：{last_exc}")

    def _decrypt_bytes_verified(self, raw_bytes: bytes) -> Optional[bytes]:
        """Decrypt C1||C3||C2 bytes and strictly verify the SM3 integrity tag C3."""
        if len(raw_bytes) <= 96:
            return None
        data_hex = raw_bytes.hex()
        para_len = self._crypt.para_len  # 64 hex chars (32 bytes)
        len_2 = 2 * para_len             # 128 hex chars (C1 = x1||y1)
        len_3 = len_2 + 64               # 192 hex chars (+ C3 = 32 bytes SM3)
        c1 = data_hex[0:len_2]
        c3 = data_hex[len_2:len_3].lower()
        c2 = data_hex[len_3:]
        if not c2 or len(c2) % 2 != 0:
            return None
        try:
            xy = self._crypt._kg(int(self.private_key, 16), c1)
            if not xy or len(xy) != len_2:
                return None
            x2 = xy[0:para_len]
            y2 = xy[para_len:len_2]
            t = sm3.sm3_kdf(xy.encode("utf8"), len(c2) / 2)
            if int(t, 16) == 0:
                return None
            m_hex = (f"%0{len(c2)}x") % (int(c2, 16) ^ int(t, 16))
            expected_c3 = sm3.sm3_hash([b for b in bytes.fromhex(f"{x2}{m_hex}{y2}")]).lower()
            if not hmac.compare_digest(expected_c3, c3):
                return None
            return bytes.fromhex(m_hex)
        except Exception:
            return None

    def decrypt(self, ciphertext: str) -> str:
        """Decrypt SM2 C1C3C2 ciphertext encoded as hex (with optional 04 prefix) or base64."""
        if not isinstance(ciphertext, str) or not ciphertext.strip():
            raise Sm2Error("密文不能为空")
        text = ciphertext.strip()
        raw_bytes: bytes
        # Detect hex vs base64
        if len(text) >= 194 and len(text) % 2 == 0 and all(c in "0123456789abcdefABCDEF" for c in text):
            raw_bytes = bytes.fromhex(text)
        else:
            try:
                raw_bytes = base64.b64decode(text, validate=True)
            except Exception as exc:
                raise Sm2Error("密文编码格式无效") from exc

        if len(raw_bytes) <= 96:
            raise Sm2Error("密文长度不足")

        # Try standard raw C1||C3||C2 first; only strip leading 0x04 if MAC check fails
        decrypted = self._decrypt_bytes_verified(raw_bytes)
        if decrypted is None and len(raw_bytes) > 97 and raw_bytes[0] == 0x04:
            decrypted = self._decrypt_bytes_verified(raw_bytes[1:])
        if decrypted is None:
            raise Sm2Error("SM2 解密校验失败")
        try:
            return decrypted.decode("utf-8")
        except UnicodeDecodeError as exc:
            raise Sm2Error("明文 UTF-8 解码失败") from exc
