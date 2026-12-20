"""Construye public/clipeamos.json, el unico archivo que lee el widget."""
from __future__ import annotations

from datetime import datetime, timezone

from .metrics import hourly_series, rolling_24h, worst_quality

STALE_S = int(2.5 * 3600)


def iso(t):
    if t is None:
        return None
    return datetime.fromtimestamp(t, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def build_feed(cfg: dict, state: dict, now: int, errors: dict | None = None, simulated=False) -> dict:
    errors = errors or {}
    accounts, qualities = [], []
    series = {}
    for a in cfg["accounts"]:
        if not a.get("enabled", True):
            continue
        acc = state.get("accounts", {}).get(a["id"], {})
        snaps, created = acc.get("snapshots", []), acc.get("created", {})
        r = rolling_24h(snaps, created)
        for k, v in hourly_series(snaps, created, now).items():
            series[k] = series.get(k, 0) + v
        last = max((s for s in snaps if s.get("ok")), key=lambda s: s["t"], default=None)
        stale = r["measured_at"] is not None and now - r["measured_at"] > STALE_S
        notes = list(r["notes"])
        if stale:
            notes.insert(0, "Dato antiguo: la ultima recogida correcta fue hace "
                            f"{(now - r['measured_at']) / 3600:.1f} h")
        info = acc.get("info", {})
        accounts.append({
            "id": a["id"],
            "name": a.get("name") or info.get("display_name") or a["id"],
            "handle": a.get("handle") or (("@" + info["username"]) if info.get("username") else None),
            "views": r["views"],
            "quality": r["quality"],
            "window_minutes": r["window_minutes"],
            "measured_at": iso(r["measured_at"]),
            "baseline_at": iso(r["baseline_at"]),
            "public_videos": len(last["v"]) if last else None,
            "followers": info.get("follower_count"),
            "stale": stale,
            "error": errors.get(a["id"]),
            "notes": notes,
        })
        if r["views"] is not None:
            qualities.append(r["quality"] if not stale else worst_quality([r["quality"], "aprox"]))

    counted = [x for x in accounts if x["views"] is not None]
    total_q = worst_quality(qualities)
    if counted and len(counted) < len(accounts):
        total_q = worst_quality([total_q, "parcial"])
    if not counted:
        total_q = "sin_datos"

    end_bucket = now - now % 3600
    hours = [end_bucket - 3600 * i for i in range(23, -1, -1)]
    return {
        "schema": 1,
        "brand": "CLIPEAMOS",
        "simulated": bool(simulated),
        "generated_at": iso(now),
        "window_hours": 24,
        "metric": "Suma de incrementos del contador view_count de cada video publico (API oficial de TikTok)",
        "total": {
            "views": sum(x["views"] for x in counted) if counted else None,
            "quality": total_q,
            "accounts_counted": len(counted),
            "accounts_total": len(accounts),
        },
        "accounts": accounts,
        "series": [{"t": iso(h), "views": series.get(h)} for h in hours],
    }
