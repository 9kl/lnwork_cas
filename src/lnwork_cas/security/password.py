# -*- coding: utf-8 -*-
"""Password hashing, complexity validation, dynamic temp password generation, and history checks."""

from __future__ import annotations

import base64
import hashlib
import hmac
import re
import secrets
import string
from typing import Iterable, Tuple

PASSWORD_ITERATIONS = 210_000

# Unambiguous character pools for dynamic temporary passwords (excludes 0/O/1/l/I)
_UPPER = "ABCDEFGHJKLMNPQRSTUVWXYZ"
_LOWER = "abcdefghijkmnopqrstuvwxyz"
_DIGITS = "23456789"
_SYMBOLS = "@#$%&*!?-_"
_ALL_SAFE = _UPPER + _LOWER + _DIGITS + _SYMBOLS


def hash_password(password: str, iterations: int = PASSWORD_ITERATIONS) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, iterations)
    return "pbkdf2_sha256${}${}${}".format(
        iterations,
        base64.urlsafe_b64encode(salt).decode("ascii"),
        base64.urlsafe_b64encode(digest).decode("ascii"),
    )


def verify_password(password: str, password_hash: str) -> bool:
    if not isinstance(password, str) or not isinstance(password_hash, str):
        return False
    try:
        algorithm, iterations_text, salt_text, digest_text = password_hash.split("$", 3)
        if algorithm != "pbkdf2_sha256":
            return False
        iterations = int(iterations_text)
        salt = base64.urlsafe_b64decode(salt_text.encode("ascii"))
        expected = base64.urlsafe_b64decode(digest_text.encode("ascii"))
        actual = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, iterations)
        return hmac.compare_digest(actual, expected)
    except Exception:
        return False


# Precomputed dummy hash to equalize timing when a username does not exist
DUMMY_PASSWORD_HASH = hash_password("Dummy!Timing#Mitigation99", iterations=PASSWORD_ITERATIONS)


def validate_password_complexity(
    password: str,
    *,
    min_length: int = 8,
    max_length: int = 64,
    username: str = "",
) -> Tuple[bool, str]:
    """Validate password complexity rules. Returns (is_valid, error_message)."""
    if not isinstance(password, str) or not password:
        return False, "密码不能为空"
    if len(password) < min_length or len(password) > max_length:
        return False, f"密码长度须在 {min_length}–{max_length} 个字符之间"
    if any(ch.isspace() for ch in password):
        return False, "密码不能包含空格或空白字符"
    has_upper = bool(re.search(r"[A-Z]", password))
    has_lower = bool(re.search(r"[a-z]", password))
    has_digit = bool(re.search(r"\d", password))
    has_special = bool(re.search(r"[^A-Za-z0-9]", password))
    if not (has_upper and has_lower and has_digit and has_special):
        return False, "密码必须同时包含大写字母、小写字母、数字和特殊字符"
    if username and len(username.strip()) >= 3 and username.strip().lower() in password.lower():
        return False, "密码不能包含登录账号"
    return True, ""


def generate_dynamic_password(length: int = 12) -> str:
    """Generate a high-entropy one-time temporary password guaranteeing all 4 char classes."""
    size = max(10, min(int(length), 32))
    chars = [
        secrets.choice(_UPPER),
        secrets.choice(_LOWER),
        secrets.choice(_DIGITS),
        secrets.choice(_SYMBOLS),
    ]
    chars.extend(secrets.choice(_ALL_SAFE) for _ in range(size - len(chars)))
    # Cryptographic Fisher-Yates shuffle
    for i in range(len(chars) - 1, 0, -1):
        j = secrets.randbelow(i + 1)
        chars[i], chars[j] = chars[j], chars[i]
    return "".join(chars)


def is_password_reused(new_password: str, recent_hashes: Iterable[str]) -> bool:
    """Return True if new_password matches any stored historical password hash."""
    for stored_hash in recent_hashes:
        if stored_hash and verify_password(new_password, stored_hash):
            return True
    return False


def hash_secret(raw_secret: str) -> str:
    """Hash a high-entropy API/subsystem secret or session token using SHA-256."""
    return hashlib.sha256(raw_secret.encode("utf-8")).hexdigest()


def verify_secret(raw_secret: str, secret_hash: str) -> bool:
    if not raw_secret or not secret_hash:
        return False
    return hmac.compare_digest(hash_secret(raw_secret), secret_hash)


def generate_token(prefix: str = "", nbytes: int = 32) -> str:
    """Generate a URL-safe cryptographically random token."""
    raw = secrets.token_urlsafe(nbytes)
    return f"{prefix}{raw}" if prefix else raw
