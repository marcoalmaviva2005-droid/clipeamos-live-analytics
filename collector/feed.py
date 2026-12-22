"""Construye public/clipeamos.json (lo que lee el widget).

Metrica: visualizaciones acumuladas de los videos PUBLICADOS HOY (dia natural en la zona
configurada, Europe/Madrid). Los videos de dias anteriores no cuentan. Cada cifra es el
contador view_count que devuelve TikTok en la ultima lectura (measured_at), no una estimacion.
"""
from __future__ import annotations

from datetime import datetime, timezone

from . import storage

STALE_S = int(2.5 * 3600)


def iso(ts):
    return datetime.fromtimestamp(ts, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ") if ts else None


def build_feed(cfg, day, state, now, errors, simulated=False):
    zone = storage.tz(cfg)
    goal, milestone = cfg["daily_goal"], cfg["milestone"]
    accounts, total_views, total_posted, ok = [], 0, 0, 0
    for acc in cfg["accounts"]:
        if not acc.get("enabled", True):
            continue
        aid = acc["id"]
        st = state["accounts"].get(aid, {})
        measured = st.get("measured_at")
        err = errors.get(aid)
        vids = []
        for vid, rec in sorted(day["accounts"].get(aid, {}).items(), key=lambda kv: kv[1]["created"]):
            last = rec["points"][-1] if rec.get("points") else None
            views = last[1] if last else None
            vids.append({
                "id": vid,
                "published": iso(rec["created"]),
                "time": datetime.fromtimestamp(rec["created"], zone).strftime("%H:%M"),
                "views": views,
                "hit": views is not None and views >= milestone,
                "gone": "gone" in rec,
                "title": rec.get("title", ""),
                "url": rec.get("url", ""),
            })
        # Solo cuentan los 3 primeros videos del dia (desde las 00:00); los siguientes se ignoran.
        # Un video borrado, o excluido a mano en config ("exclude"), deja su hueco al siguiente.
        skip = set(cfg.get("exclude", {}).get(day["date"], []))
        vids = [v for v in vids if not v["gone"] and v["id"] not in skip][:goal]
        views = sum(v["views"] or 0 for v in vids)
        stale = measured is None or now - measured > STALE_S
        if not err and not stale:
            ok += 1
        total_views += views
        total_posted += len(vids)
        info = st.get("info", {})
        accounts.append({
            "id": aid,
            "name": acc.get("name") or aid,
            "handle": acc.get("handle") or (("@" + info["username"]) if info.get("username") else ""),
            "views": views,
            "posted": len(vids),
            "goal": goal,
            "videos": vids,
            "measured_at": iso(measured),
            "stale": stale,
            "error": err or (None if measured else "Sin datos todavía"),
        })
    return {
        "schema": 2,
        "brand": "CLIPEAMOS",
        "simulated": simulated,
        "generated_at": iso(now),
        "date": day["date"],
        "timezone": cfg["timezone"],
        "metric": "Visualizaciones de los vídeos publicados hoy (contador de TikTok en la última lectura)",
        "milestone": milestone,
        "total": {"views": total_views, "posted": total_posted, "goal": goal * len(accounts),
                  "complete": ok == len(accounts)},
        "accounts": accounts,
    }
