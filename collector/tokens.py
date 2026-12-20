"""Almacen cifrado de tokens OAuth (nunca contrasenas).

Los tokens se guardan cifrados con Fernet (AES-128-CBC + HMAC-SHA256) en
secrets/tokens.enc. La clave vive SOLO en:
  * el secreto de GitHub CLIPEAMOS_TOKENS_KEY (para el recolector en la nube)
  * .secrets/tokens.key en tu PC (ignorado por git), para autorizar cuentas.
"""
from __future__ import annotations

import json
import os
from pathlib import Path

from cryptography.fernet import Fernet

ROOT = Path(__file__).resolve().parent.parent
TOKENS_FILE = ROOT / "secrets" / "tokens.enc"
LOCAL_KEY_FILE = ROOT / ".secrets" / "tokens.key"


def load_key(create=False) -> bytes:
    env = os.environ.get("CLIPEAMOS_TOKENS_KEY", "").strip()
    if env:
        return env.encode()
    if LOCAL_KEY_FILE.exists():
        return LOCAL_KEY_FILE.read_text().strip().encode()
    if not create:
        raise RuntimeError("Falta la clave CLIPEAMOS_TOKENS_KEY")
    key = Fernet.generate_key()
    LOCAL_KEY_FILE.parent.mkdir(parents=True, exist_ok=True)
    LOCAL_KEY_FILE.write_text(key.decode())
    return key


def load_tokens(key: bytes) -> dict:
    if not TOKENS_FILE.exists():
        return {}
    return json.loads(Fernet(key).decrypt(TOKENS_FILE.read_bytes()))


def save_tokens(key: bytes, tokens: dict) -> None:
    TOKENS_FILE.parent.mkdir(parents=True, exist_ok=True)
    tmp = TOKENS_FILE.with_suffix(".tmp")
    tmp.write_bytes(Fernet(key).encrypt(json.dumps(tokens, sort_keys=True).encode()))
    tmp.replace(TOKENS_FILE)
