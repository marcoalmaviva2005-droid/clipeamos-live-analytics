"""Recolector: se ejecuta cada hora en GitHub Actions.

1. Descifra los tokens OAuth y los refresca si caducan pronto (y los guarda al momento,
   porque TikTok invalida el refresh token anterior).
2. Descarga los contadores view_count de todos los videos publicos de cada cuenta.
3. Guarda la instantanea, recalcula la ventana de 24 h y escribe public/clipeamos.json.

Uso:  python -m collector.collect
Variables: TIKTOK_CLIENT_KEY, TIKTOK_CLIENT_SECRET, CLIPEAMOS_TOKENS_KEY
"""
from __future__ import annotations

import os
import sys
import time

from . import storage, tiktok, tokens
from .feed import build_feed

REFRESH_MARGIN_S = 20 * 60


def log(msg):
    print(time.strftime("%H:%M:%S"), msg, flush=True)


def main() -> int:
    cfg = storage.load_config()
    state = storage.load_state()
    now = int(time.time())
    client_key = os.environ.get("TIKTOK_CLIENT_KEY", "")
    client_secret = os.environ.get("TIKTOK_CLIENT_SECRET", "")
    errors = {}

    try:
        key = tokens.load_key()
        store = tokens.load_tokens(key)
    except Exception as e:  # sin clave no podemos hacer nada salvo publicar el estado actual
        log(f"ERROR clave/tokens: {e}")
        key, store = None, {}

    for acc in cfg["accounts"]:
        if not acc.get("enabled", True):
            continue
        aid = acc["id"]
        tok = store.get(aid)
        if not tok:
            errors[aid] = "Cuenta sin autorizar (ejecuta tools/authorize.py)"
            log(f"{aid}: sin autorizar")
            continue
        try:
            if tok["expires_at"] - now < REFRESH_MARGIN_S:
                if not client_key or not client_secret:
                    raise tiktok.TikTokError("Faltan TIKTOK_CLIENT_KEY / TIKTOK_CLIENT_SECRET")
                new = tiktok.refresh(client_key, client_secret, tok["refresh_token"])
                tok.update(new)
                store[aid] = tok
                # guardar YA: el refresh token anterior ha dejado de valer
                tokens.save_tokens(key, store, tokens.RUNTIME_TOKENS_FILE)
                log(f"{aid}: token refrescado")
        except tiktok.TikTokError as e:
            errors[aid] = f"No se pudo refrescar el token: {e}. Reautoriza la cuenta."
            log(f"{aid}: ERROR refresh {e}")
            continue

        acc_state = state["accounts"].setdefault(aid, {})
        try:
            info = tiktok.user_info(tok["access_token"])
            acc_state["info"] = {k: info.get(k) for k in
                                 ("display_name", "username", "follower_count", "video_count", "likes_count")}
        except tiktok.TikTokError as e:
            log(f"{aid}: aviso user/info {e}")

        try:
            t0 = int(time.time())
            videos = tiktok.list_videos(tok["access_token"])
        except tiktok.TikTokError as e:
            errors[aid] = f"Lista de videos incompleta: {e}"
            log(f"{aid}: ERROR video/list {e}")
            continue
        storage.add_snapshot(acc_state, t0, videos)
        storage.append_totals(t0, aid, sum(v for v, _ in videos.values()), len(videos),
                              acc_state.get("info", {}).get("follower_count"))
        log(f"{aid}: {len(videos)} videos, suma contadores {sum(v for v, _ in videos.values())}")

    now = int(time.time())
    for acc_state in state["accounts"].values():
        storage.prune(acc_state, now)
    storage.write_json(storage.STATE_FILE, state, compact=True)
    feed = build_feed(cfg, state, now, errors)
    storage.write_json(storage.FEED_FILE, feed)
    log(f"TOTAL 24h: {feed['total']['views']} ({feed['total']['quality']})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
