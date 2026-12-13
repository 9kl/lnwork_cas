# -*- coding: utf-8 -*-
"""SM2 cryptography tests including cross-runtime Node `sm-crypto` -> Python `gmssl` verification."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import pytest

from lnwork_cas.security.sm2 import Sm2Cipher, Sm2Error, generate_sm2_keypair, public_key_for_frontend


def test_sm2_python_roundtrip():
    priv, pub = generate_sm2_keypair()
    cipher = Sm2Cipher(pub, priv)
    for sample in ["admin", "P@ssw0rd!2026", "领数云CAS认证测试#123"]:
        encrypted = cipher.encrypt_hex(sample)
        assert cipher.decrypt(encrypted) == sample
        assert cipher.decrypt("04" + encrypted) == sample


def test_sm2_rejects_tampered_ciphertext():
    priv, pub = generate_sm2_keypair()
    cipher = Sm2Cipher(pub, priv)
    valid = cipher.encrypt_hex("secret-payload")
    # Flip last hex nibble (tamper C2) -> SM3 MAC verification must reject!
    flipped = valid[:-1] + ("0" if valid[-1] != "0" else "1")
    with pytest.raises(Sm2Error):
        cipher.decrypt(flipped)
    with pytest.raises(Sm2Error):
        cipher.decrypt("not-valid-ciphertext")
    with pytest.raises(Sm2Error):
        cipher.decrypt("00" * 100)


def test_sm2_node_sm_crypto_interop():
    """Verify ciphertexts produced by frontend `sm-crypto` decrypt cleanly on Python backend."""
    node = shutil.which("node")
    frontend_dir = Path(__file__).resolve().parents[1] / "frontend"
    if not node or not (frontend_dir / "node_modules" / "sm-crypto").exists():
        pytest.skip("Node or frontend/node_modules/sm-crypto not available")

    priv, pub = generate_sm2_keypair()
    frontend_pub = public_key_for_frontend(pub)
    plaintext = "Lsy#Cas@2026_中文测试"

    script = (
        "const { sm2 } = require('sm-crypto');\n"
        "const ct = sm2.doEncrypt(process.argv[1], process.argv[2], 1);\n"
        "process.stdout.write(ct);\n"
    )
    proc = subprocess.run(
        [node, "-e", script, plaintext, frontend_pub],
        cwd=str(frontend_dir),
        capture_output=True,
        text=True,
        check=True,
    )
    js_ciphertext = proc.stdout.strip()
    assert len(js_ciphertext) > 192

    cipher = Sm2Cipher(pub, priv)
    assert cipher.decrypt(js_ciphertext) == plaintext
