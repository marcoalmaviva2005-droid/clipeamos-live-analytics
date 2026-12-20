"""PRUEBA REAL de la API de TikTok con una cuenta ya autorizada (sin GitHub).

Comprueba, con datos reales:
  1. que el token funciona (y lo refresca si hace falta),
  2. que /v2/user/info/ devuelve el perfil,
  3. que /v2/video/list/ devuelve los videos de la ultima semana con view_count,
     marcando los publicados HOY (hora de Madrid), que son los que cuenta el widget,
  4. (opcional) que los contadores suben entre dos lecturas.

Uso:
    python tools/probe.py influenciados
    python tools/probe.py influenciados --wait 15     (segunda lectura 15 min despues)
"""
from __future__ import annotations

import argparse
import getpass
import os
import sys
import time
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from collector import storage, tiktok, tokens  # noqa: E402

ZONE = storage.tz(storage.load_config())


def fmt(n):
    return f"{n:,}".replace(",", ".")


def snapshot(access_token):
    t0 = time.time()
    since = storage.day_start(int(t0), ZONE) - (storage.TRACK_DAYS - 1) * 86400
    videos = tiktok.recent_videos(access_token, since)
    return videos, time.time() - t0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("account_id")
    ap.add_argument("--wait", type=float, default=0, help="minutos hasta la segunda lectura")
    run(ap.parse_args())


def run(args):
    try:
        key = tokens.load_key()
    except RuntimeError:
        sys.exit(f"Todavia no hay ninguna cuenta autorizada. Ejecuta: python tools/authorize.py {args.account_id}")
    store = tokens.load_tokens(key)
    tok = store.get(args.account_id)
    if not tok:
        sys.exit(f"'{args.account_id}' no esta autorizada. Ejecuta: python tools/authorize.py {args.account_id}")

    if tok["expires_at"] - time.time() < 300:
        print("El access token ha caducado: se refresca (TikTok rota tambien el refresh token).")
        ck = os.environ.get("TIKTOK_CLIENT_KEY") or input("Client key: ").strip()
        cs = os.environ.get("TIKTOK_CLIENT_SECRET") or getpass.getpass("Client secret (oculto): ").strip()
        tok.update(tiktok.refresh(ck, cs, tok["refresh_token"]))
        store[args.account_id] = tok
        tokens.save_tokens(key, store)
        print("Token refrescado y guardado.\n")

    print(f"Permisos concedidos: {tok.get('scope')}")
    print(f"Access token valido hasta:  {datetime.fromtimestamp(tok['expires_at']):%d/%m/%Y %H:%M}")
    print(f"Refresh token valido hasta: {datetime.fromtimestamp(tok['refresh_expires_at']):%d/%m/%Y %H:%M}\n")

    try:
        info = tiktok.user_info(tok["access_token"])
        print(f"Cuenta: @{info.get('username')}  ({info.get('display_name')})")
        print(f"Seguidores: {fmt(info.get('follower_count') or 0)}   Likes: {fmt(info.get('likes_count') or 0)}"
              f"   Videos publicos (segun perfil): {info.get('video_count')}")
    except tiktok.TikTokError as e:
        info = {}
        print(f"AVISO user/info: {e}")

    videos, secs = snapshot(tok["access_token"])
    today = storage.day_of(int(time.time()), ZONE)
    total = sum(v["views"] for v in videos.values())
    print(f"\nvideo/list: {len(videos)} videos de los ultimos {storage.TRACK_DAYS} dias, leidos en {secs:.1f} s")
    for vid, v in sorted(videos.items(), key=lambda kv: -kv[1]["created"]):
        d = datetime.fromtimestamp(v["created"], ZONE)
        tag = "HOY" if d.strftime("%Y-%m-%d") == today else "   "
        print(f"   {tag} {d:%d/%m %H:%M}  {fmt(v['views']):>10} vistas  {fmt(v['likes']):>8} likes  {v['url'] or vid}")
    n_today = sum(1 for v in videos.values()
                  if storage.day_of(v["created"], ZONE) == today)
    print(f"Publicados hoy ({today}, hora de Madrid): {n_today} -> "
          f"{fmt(sum(v['views'] for v in videos.values() if storage.day_of(v['created'], ZONE) == today))} vistas")
    if not videos:
        print("\nRESULTADO: la API responde pero NO devuelve videos de la ultima semana. Si la cuenta ha")
        print("publicado en estos dias, el sandbox no esta dando datos reales -> docs/INSTALACION.md, anexo A.")
        return
    if total == 0:
        print("\nRESULTADO: todos los contadores son 0: datos no reales (sandbox).")
        return

    if args.wait:
        print(f"\nEsperando {args.wait:g} min para la segunda lectura...")
        time.sleep(args.wait * 60)
        videos2, _ = snapshot(tok["access_token"])
        total2 = sum(v["views"] for v in videos2.values())
        grew = sum(1 for k, v in videos2.items() if k in videos and v["views"] > videos[k]["views"])
        print(f"Segunda lectura: +{fmt(total2 - total)} vistas en {args.wait:g} min;"
              f" {grew} videos con el contador en aumento.")
        if total2 > total:
            print("RESULTADO: contadores reales y en movimiento.")
        else:
            print("RESULTADO: sin cambios en este intervalo (normal si ahora hay poca actividad).")
    else:
        print("\nRESULTADO: datos reales recibidos. Para confirmar que se actualizan, repite con --wait 15.")


if __name__ == "__main__":
    try:
        main()
    except tiktok.TikTokError as e:
        sys.exit(f"ERROR de la API de TikTok: {e} (codigo {e.code}, HTTP {e.status})")
