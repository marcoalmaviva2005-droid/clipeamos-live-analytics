"""Almacen cifrado de tokens OAuth (nunca contrasenas).

Dos copias cifradas con Fernet (AES-128-CBC + HMAC-SHA256):
  * secrets/tokens.enc  -> la escribe tools/authorize.py en tu PC y la subes a la rama main.
  * data/tokens.enc     -> la escribe el recolector (rama "data") cada vez que TikTok rota un token.
Al leer se combinan y, por cuenta, gana el token emitido mas recientemente
(el de mayor refresh_expires_at).

La clave vive SOLO en el secreto de GitHub CLIPEAMOS_TOKENS_KEY y en
.secrets/tokens.key de tu PC (ignorado por git).
"""
from __future__ import annotations

import json
import os
from pathlib import Path

from cryptography.fernet import Fernet

ROOT = Path(__file__).resolve().parent.parent
TOKENS_FILE = ROOT / "secrets" / "tokens.enc"
RUNTIME_TOKENS_FILE = ROOT / "data" / "tokens.enc"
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


def _read(path: Path, key: bytes) -> dict:
    if not path.exists():
        return {}
    return json.loads(Fernet(key).decrypt(path.read_bytes()))


def load_tokens(key: bytes) -> dict:
    merged = {}
    for path in (TOKENS_FILE, RUNTIME_TOKENS_FILE):
        for aid, tok in _read(path, key).items():
            cur = merged.get(aid)
            if cur is None or tok.get("refresh_expires_at", 0) >= cur.get("refresh_expires_at", 0):
                merged[aid] = tok
    return merged


def save_tokens(key: bytes, tokens: dict, path: Path | None = None) -> None:
    path = Path(path or TOKENS_FILE)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_bytes(Fernet(key).encrypt(json.dumps(tokens, sort_keys=True).encode()))
    tmp.replace(path)
