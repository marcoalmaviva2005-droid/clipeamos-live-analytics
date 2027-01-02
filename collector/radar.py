"""Construye public/radar.json: TODOS los videos de los ultimos dias y a que ritmo suben.

Las vistas son contadores reales de TikTok. "gain" es la diferencia real entre la ultima
lectura y otra anterior, y "gain_min" los minutos que pasaron entre las dos. "curve" reparte
las vistas entre horas exactas interpolando lecturas: sirve para dibujar, no como cifra.
"marks" son las vistas al empezar cada uno de los ultimos 7 dias (el ultimo es hoy).
"""
from __future__ import annotations

import io
import urllib.request

from . import storage
from .feed import iso

MIN_GAP_S = 45 * 60
HOURS = 24
DAYS = 7
COVER_SIZE = (150, 200)


def views_at(created, points, t):
    """Vistas en el instante t, interpolando entre lecturas (0 al publicarse)."""
    prev = (created, 0)
    if t <= created:
        return 0
    for p in points:
        if p[0] >= t:
            span = p[0] - prev[0]
            return prev[1] + (p[1] - prev[1]) * (t - prev[0]) / span if span > 0 else p[1]
        prev = (p[0], p[1])
    return prev[1]


def gained(created, points, since):
    """Vistas ganadas desde since. Si el seguimiento empezo despues, solo lo medido."""
    if not points:
        return 0
    first = points[0]
    if since < first[0] and created < since:
        base = first[1]
    else:
        base = views_at(created, points, since)
    return max(0, round(points[-1][1] - base))


def last_gain(created, points):
    """(vistas ganadas, minutos) respecto a la lectura de hace al menos 45 minutos."""
    last = points[-1]
    ref = next((p for p in reversed(points[:-1]) if last[0] - p[0] >= MIN_GAP_S), None)
    if ref is None:
        if len(points) > 1 and points[0][0] - created > 2 * 3600:
            ref = points[0]
        elif last[0] - created <= 2 * 3600:
            ref = (created, 0)
        else:
            return 0, 0
    return max(0, last[1] - ref[1]), max(1, round((last[0] - ref[0]) / 60))


def is_campaign(cfg, title, vid=None):
    """False si el video esta en config "not_campaign_ids" o su titulo lleva una etiqueta de
    "not_campaign": sus vistas no suman."""
    if vid is not None and str(vid) in map(str, cfg.get("not_campaign_ids", [])):
        return False
    words = str(title or "").lower().replace("#", " ").split()
    return not any(t.lower().lstrip("#") in words for t in cfg.get("not_campaign", []))


def next_ones(cfg, days):
    """Config "not_campaign_next": el primer video que esa cuenta suba desde "after" (en 6 horas)
    no es de campana. Sirve para avisar antes de subirlo, cuando aun no tiene id."""
    out = []
    for rule in cfg.get("not_campaign_next", []):
        found = [(rec["created"], vid) for day in days
                 for vid, rec in day["accounts"].get(rule["account"], {}).items()
                 if 0 <= rec["created"] - rule["after"] <= 6 * 3600]
        out += [min(found)[1]] if found else []
    return out


def growing(cfg, account, created):
    """Config "not_campaign_since": todo lo que esa cuenta suba desde esa hora es para crecer,
    no de campana. Lo anterior sigue contando."""
    since = cfg.get("not_campaign_since", {}).get(account)
    return since is not None and created >= since


def build_radar(cfg, days, state, now):
    cfg = {**cfg, "not_campaign_ids": [*cfg.get("not_campaign_ids", []), *next_ones(cfg, days)]}
    zone = storage.tz(cfg)
    midnight = storage.day_start(now, zone)
    starts = [midnight]
    while len(starts) < DAYS:
        starts.insert(0, storage.day_start(starts[0] - 12 * 3600, zone))
    videos, accounts = [], []
    for acc in cfg["accounts"]:
        if not acc.get("enabled", True):
            continue
        aid = acc["id"]
        total = {"views": 0, "today": 0, "day": 0, "videos": 0}
        for day in days:
            for vid, rec in day["accounts"].get(aid, {}).items():
                pts = rec.get("points") or []
                if "gone" in rec or not pts:
                    continue
                created, end = rec["created"], pts[-1][0]
                gain, minutes = last_gain(created, pts)
                marks = [views_at(created, pts, end - 3600 * k) for k in range(HOURS, -1, -1)]
                today, last = gained(created, pts, midnight), gained(created, pts, now - 86400)
                counts = is_campaign(cfg, rec.get("title"), vid) and not growing(cfg, aid, created)
                videos.append({
                    "id": vid, "account": aid, "created": created, "views": pts[-1][1],
                    "gain": gain, "gain_min": minutes,
                    "today": today, "day": last, "campaign": counts,
                    "marks": [round(views_at(created, pts, t)) for t in starts],
                    "rate": round(gain * 60 / minutes) if minutes else 0,
                    "curve": [max(0, round(b - a)) for a, b in zip(marks, marks[1:])],
                    "title": rec.get("title", ""), "url": rec.get("url", ""),
                })
                if not counts:
                    continue
                total["views"] += pts[-1][1]
                total["today"] += today
                total["day"] += last
                total["videos"] += 1
        accounts.append({"id": aid, "name": acc.get("name") or aid, **total,
                         "measured_at": iso(state["accounts"].get(aid, {}).get("measured_at"))})
    videos.sort(key=lambda v: (-v["rate"], -v["created"]))
    return {"schema": 1, "generated_at": iso(now), "days": len(days), "accounts": accounts,
            "total": {k: sum(a[k] for a in accounts) for k in ("views", "today", "day", "videos")},
            "videos": videos}


def save_covers(urls, keep, folder, log=print):
    """Descarga y encoge las portadas que falten, y borra las que ya no hacen falta."""
    folder.mkdir(parents=True, exist_ok=True)
    keep = set(keep)
    for f in folder.glob("*.jpg"):
        if f.stem not in keep:
            f.unlink()
    for vid in keep:
        path = folder / f"{vid}.jpg"
        if path.exists() or not urls.get(vid):
            continue
        try:
            from PIL import Image, ImageOps
            with urllib.request.urlopen(urls[vid], timeout=15) as r:
                img = Image.open(io.BytesIO(r.read(8_000_000))).convert("RGB")
            ImageOps.fit(img, COVER_SIZE).save(path, "JPEG", quality=78, optimize=True)
        except Exception as e:  # una portada nunca debe romper la recogida
            log(f"portada {vid}: {type(e).__name__}")
    return {f.stem for f in folder.glob("*.jpg")}
