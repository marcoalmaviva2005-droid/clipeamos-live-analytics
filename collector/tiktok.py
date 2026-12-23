"""Cliente minimo de la API oficial de TikTok (v2) para cuentas propias autorizadas.

Endpoints verificados en developers.tiktok.com (dic. 2026):
  POST https://open.tiktokapis.com/v2/oauth/token/   (code / refresh_token)
  GET  https://open.tiktokapis.com/v2/user/info/     (user.info.basic/profile/stats)
  POST https://open.tiktokapis.com/v2/video/list/    (video.list, solo videos publicos, max 20 por pagina)
Los refresh tokens rotan: tras refrescar, el anterior deja de funcionar.
"""
from __future__ import annotations

import json
import time
import urllib.error
import urllib.parse
import urllib.request

API = "https://open.tiktokapis.com/v2"
AUTHORIZE_URL = "https://www.tiktok.com/v2/auth/authorize/"
SCOPES = "user.info.basic,user.info.profile,user.info.stats,video.list"
USER_FIELDS = "open_id,display_name,username,follower_count,video_count,likes_count"
VIDEO_FIELDS = "id,create_time,view_count,like_count,comment_count,share_count,title,share_url,cover_image_url"
MAX_PAGES = 10  # solo se leen los videos recientes; 200 como tope de seguridad


class TikTokError(Exception):
    def __init__(self, message, code=None, status=None):
        super().__init__(message)
        self.code = code
        self.status = status


def _request(method, url, *, headers=None, data=None, retries=3):
    for attempt in range(retries):
        req = urllib.request.Request(url, data=data, method=method, headers=headers or {})
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            body = e.read().decode("utf-8", "replace")
            if e.code in (429, 500, 502, 503, 504) and attempt < retries - 1:
                time.sleep(2 ** attempt * 3)
                continue
            try:
                payload = json.loads(body)
            except ValueError:
                payload = {}
            err = payload.get("error") or {}
            if isinstance(err, str):
                raise TikTokError(f"HTTP {e.code}: {payload.get('error_description', err)}", err, e.code)
            raise TikTokError(f"HTTP {e.code}: {err.get('message') or body[:200]}", err.get("code"), e.code)
        except urllib.error.URLError as e:
            if attempt < retries - 1:
                time.sleep(2 ** attempt * 3)
                continue
            raise TikTokError(f"Red: {e.reason}")


def _check(payload):
    err = payload.get("error") or {}
    if isinstance(err, dict) and err.get("code") not in (None, "", "ok"):
        raise TikTokError(err.get("message") or err.get("code"), err.get("code"))
    return payload.get("data") or {}


def _token_call(params):
    data = urllib.parse.urlencode(params).encode()
    payload = _request("POST", f"{API}/oauth/token/", data=data,
                       headers={"Content-Type": "application/x-www-form-urlencoded",
                                "Cache-Control": "no-cache"})
    if "access_token" not in payload:
        raise TikTokError(payload.get("error_description") or payload.get("error") or "Respuesta de token invalida",
                          payload.get("error"))
    now = int(time.time())
    return {
        "access_token": payload["access_token"],
        "refresh_token": payload["refresh_token"],
        "open_id": payload.get("open_id"),
        "scope": payload.get("scope"),
        "expires_at": now + int(payload.get("expires_in", 7200)),
        "refresh_expires_at": now + int(payload.get("refresh_expires_in", 180 * 86400)),
    }


def exchange_code(client_key, client_secret, code, redirect_uri, code_verifier):
    return _token_call({
        "client_key": client_key, "client_secret": client_secret, "code": code,
        "grant_type": "authorization_code", "redirect_uri": redirect_uri,
        "code_verifier": code_verifier,
    })


def refresh(client_key, client_secret, refresh_token):
    return _token_call({
        "client_key": client_key, "client_secret": client_secret,
        "grant_type": "refresh_token", "refresh_token": refresh_token,
    })


def user_info(access_token, fields=USER_FIELDS):
    url = f"{API}/user/info/?fields={urllib.parse.quote(fields, safe=',')}"
    payload = _request("GET", url, headers={"Authorization": f"Bearer {access_token}"})
    return _check(payload).get("user") or {}


def recent_videos(access_token, since_ts):
    """Videos publicos publicados desde since_ts (epoch s), con sus contadores.

    video/list devuelve los videos del mas nuevo al mas antiguo, asi que basta con leer
    paginas hasta que una pagina entera sea anterior a since_ts (normalmente 1 peticion).
    Devuelve {id: {...}}. Lanza TikTokError si la lista no se completa.
    """
    url = f"{API}/video/list/?fields={VIDEO_FIELDS}"
    headers = {"Authorization": f"Bearer {access_token}", "Content-Type": "application/json"}
    videos, cursor = {}, None
    for _ in range(MAX_PAGES):
        body = {"max_count": 20}
        if cursor is not None:
            body["cursor"] = cursor
        data = _check(_request("POST", url, headers=headers, data=json.dumps(body).encode()))
        page = data.get("videos") or []
        for v in page:
            if v.get("id") is None or v.get("view_count") is None or not v.get("create_time"):
                raise TikTokError("La API no devolvio view_count/create_time: revisa el scope video.list")
            ct = int(v["create_time"])
            if ct >= since_ts:
                videos[str(v["id"])] = {
                    "created": ct,
                    "views": int(v["view_count"]),
                    "likes": int(v.get("like_count") or 0),
                    "comments": int(v.get("comment_count") or 0),
                    "shares": int(v.get("share_count") or 0),
                    "title": (v.get("title") or "")[:80],
                    "url": (v.get("share_url") or "").split("?")[0],
                    "cover": v.get("cover_image_url") or "",
                }
        if not data.get("has_more") or (page and all(int(v["create_time"]) < since_ts for v in page)):
            return videos
        new_cursor = data.get("cursor")
        if new_cursor is None or new_cursor == cursor:
            raise TikTokError("Paginacion inconsistente")
        cursor = new_cursor
    raise TikTokError("Demasiadas paginas: lista incompleta")
