"""PRUEBA REAL de la API de TikTok con una cuenta ya autorizada (sin GitHub).

Comprueba, con datos reales:
  1. que el token funciona (y lo refresca si hace falta),
  2. que /v2/user/info/ devuelve el perfil,
  3. que /v2/video/list/ devuelve TODOS los videos publicos con view_count,
  4. (opcional) que los contadores suben entre dos lecturas -> el metodo de 24 h es viable.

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

from collector import tiktok, tokens  # noqa: E402


def fmt(n):
    return f"{n:,}".replace(",", ".")


def snapshot(access_token):
    t0 = time.time()
    videos = tiktok.list_videos(access_token)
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
    total = sum(v for v, _ in videos.values())
    print(f"\nvideo/list: {len(videos)} videos recibidos en {secs:.1f} s ({-(-len(videos) // 20)} peticiones)")
    print(f"Suma de view_count de todos los videos publicos: {fmt(total)}")
    if info.get("video_count") is not None and info["video_count"] != len(videos):
        print(f"AVISO: el perfil dice {info['video_count']} videos y la lista trae {len(videos)}.")
    top = sorted(videos.items(), key=lambda kv: -kv[1][0])[:5]
    for vid, (views, ct) in top:
        print(f"   {datetime.fromtimestamp(ct):%d/%m/%Y}  {fmt(views):>12} vistas  https://www.tiktok.com/video/{vid}")
    if not videos:
        print("\nRESULTADO: la API responde pero NO devuelve videos. Si la cuenta tiene videos publicos,")
        print("el sandbox no esta dando datos reales -> ver docs/INSTALACION.md, anexo A.")
        return
    if total == 0:
        print("\nRESULTADO: todos los contadores son 0: datos no reales (sandbox).")
        return

    if args.wait:
        print(f"\nEsperando {args.wait:g} min para la segunda lectura...")
        time.sleep(args.wait * 60)
        videos2, _ = snapshot(tok["access_token"])
        total2 = sum(v for v, _ in videos2.values())
        grew = sum(1 for k, (v, _) in videos2.items() if k in videos and v > videos[k][0])
        print(f"Segunda lectura: suma {fmt(total2)}  ->  +{fmt(total2 - total)} vistas en {args.wait:g} min;"
              f" {grew} videos con el contador en aumento.")
        if total2 > total:
            print("RESULTADO: contadores reales y en movimiento. El calculo de 24 h es viable.")
        else:
            print("RESULTADO: sin cambios en este intervalo (normal si la cuenta tiene poca actividad ahora mismo).")
    else:
        print("\nRESULTADO: datos reales recibidos. Para confirmar que se actualizan, repite con --wait 15.")


if __name__ == "__main__":
    try:
        main()
    except tiktok.TikTokError as e:
        sys.exit(f"ERROR de la API de TikTok: {e} (codigo {e.code}, HTTP {e.status})")
