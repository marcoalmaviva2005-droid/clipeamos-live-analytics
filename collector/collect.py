"""Recolector: se ejecuta cada hora en GitHub Actions.

1. Descifra los tokens OAuth y los refresca si caducan pronto (y los guarda al momento,
   porque TikTok invalida el refresh token anterior).
2. Lee los videos publicados en los ultimos 7 dias de cada cuenta (normalmente 1 peticion).
3. Anota sus contadores en data/days/AAAA-MM-DD.json (dia de publicacion, hora de Madrid)
   y escribe public/clipeamos.json con los videos publicados HOY.

Uso:  python -m collector.collect
Variables: TIKTOK_CLIENT_KEY, TIKTOK_CLIENT_SECRET, CLIPEAMOS_TOKENS_KEY
"""
from __future__ import annotations

import os
import sys
import time

from . import storage, tiktok, tokens
from .feed import build_feed
from .radar import build_radar, save_covers

REFRESH_MARGIN_S = 20 * 60


def log(msg):
    print(time.strftime("%H:%M:%S"), msg, flush=True)


def main() -> int:
    cfg = storage.load_config()
    zone = storage.tz(cfg)
    state = storage.load_state()
    days = storage.Days()
    now = int(time.time())
    client_key = os.environ.get("TIKTOK_CLIENT_KEY", "")
    client_secret = os.environ.get("TIKTOK_CLIENT_SECRET", "")
    errors = {}
    covers = {}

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
            errors[aid] = "Cuenta sin autorizar"
            log(f"{aid}: sin autorizar")
            continue
        try:
            if tok["expires_at"] - now < REFRESH_MARGIN_S:
                if not client_key or not client_secret:
                    raise tiktok.TikTokError("Faltan TIKTOK_CLIENT_KEY / TIKTOK_CLIENT_SECRET")
                tok.update(tiktok.refresh(client_key, client_secret, tok["refresh_token"]))
                store[aid] = tok
                # guardar YA: el refresh token anterior ha dejado de valer
                tokens.save_tokens(key, store, tokens.RUNTIME_TOKENS_FILE)
                log(f"{aid}: token refrescado")
        except tiktok.TikTokError as e:
            errors[aid] = "Reautoriza la cuenta"
            log(f"{aid}: ERROR refresh {e}")
            continue

        acc_state = state["accounts"].setdefault(aid, {})
        try:
            info = tiktok.user_info(tok["access_token"])
            acc_state["info"] = {k: info.get(k) for k in
                                 ("display_name", "username", "follower_count", "video_count")}
        except tiktok.TikTokError as e:
            log(f"{aid}: aviso user/info {e}")

        since = storage.day_start(now, zone) - (storage.TRACK_DAYS - 1) * 86400
        try:
            t0 = int(time.time())
            videos = tiktok.recent_videos(tok["access_token"], since)
        except tiktok.TikTokError as e:
            errors[aid] = "Error al leer los vídeos"
            log(f"{aid}: ERROR video/list {e}")
            continue
        days.record(zone, aid, t0, videos, since)
        acc_state["measured_at"] = t0
        covers.update({vid: v["cover"] for vid, v in videos.items() if v.get("cover")})
        today = storage.day_of(t0, zone)
        n_today = sum(1 for v in videos.values() if storage.day_of(v["created"], zone) == today)
        log(f"{aid}: {len(videos)} videos en {storage.TRACK_DAYS} dias, {n_today} publicados hoy")

    days.save()
    storage.write_json(storage.STATE_FILE, state, compact=True)
    now = int(time.time())
    feed = build_feed(cfg, days.get(storage.day_of(now, zone)), state, now, errors)
    storage.write_json(storage.FEED_FILE, feed)
    recent = [days.get(storage.day_of(now - k * 86400, zone)) for k in range(storage.TRACK_DAYS)]
    radar = build_radar(cfg, recent, state, now)
    have = save_covers(covers, [v["id"] for v in radar["videos"]], storage.FEED_FILE.parent / "covers", log)
    for v in radar["videos"]:
        v["cover"] = f"covers/{v['id']}.jpg" if v["id"] in have else ""
    storage.write_json(storage.FEED_FILE.parent / "radar.json", radar, compact=True)
    log(f"HOY {feed['date']}: {feed['total']['views']} vistas, "
        f"{feed['total']['posted']}/{feed['total']['goal']} videos")
    return 0


if __name__ == "__main__":
    sys.exit(main())
