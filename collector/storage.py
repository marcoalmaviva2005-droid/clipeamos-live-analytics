"""Almacenamiento historico en el propio repositorio (gratuito y versionado).

data/state.json          instantaneas por video de las ultimas ~30 h (para la ventana movil)
data/totals/AAAA-MM.csv  historico ligero permanente: suma de contadores por cuenta y hora
public/clipeamos.json    salida que lee el widget
"""
from __future__ import annotations

import csv
import json
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
STATE_FILE = ROOT / "data" / "state.json"
TOTALS_DIR = ROOT / "data" / "totals"
FEED_FILE = ROOT / "public" / "clipeamos.json"
CONFIG_FILE = ROOT / "config" / "accounts.json"
KEEP_S = 30 * 3600


def load_config(path=None) -> dict:
    cfg = json.loads(Path(path or CONFIG_FILE).read_text(encoding="utf-8"))
    ids = [a["id"] for a in cfg["accounts"]]
    if len(ids) != len(set(ids)):
        raise ValueError("IDs de cuenta repetidos en config/accounts.json")
    return cfg


def load_state(path=None) -> dict:
    path = Path(path or STATE_FILE)
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    return {"schema": 1, "accounts": {}}


def write_json(path, obj, compact=False):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    if compact:
        tmp.write_text(json.dumps(obj, separators=(",", ":"), sort_keys=True), encoding="utf-8")
    else:
        tmp.write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(path)


def add_snapshot(acc_state: dict, t: int, videos: dict) -> None:
    """videos: {id: (views, create_time)} de una lista COMPLETA."""
    created = acc_state.setdefault("created", {})
    for vid, (_, ct) in videos.items():
        if ct:
            created[vid] = ct
    acc_state.setdefault("snapshots", []).append(
        {"t": t, "ok": True, "v": {vid: views for vid, (views, _) in videos.items()}})


def prune(acc_state: dict, now: int) -> None:
    snaps = [s for s in acc_state.get("snapshots", []) if s["t"] >= now - KEEP_S]
    acc_state["snapshots"] = snaps
    seen = set()
    for s in snaps:
        seen.update(s["v"])
    acc_state["created"] = {k: v for k, v in acc_state.get("created", {}).items() if k in seen}


def append_totals(t: int, account_id: str, views_sum: int, n_videos: int, followers, root=None):
    dt = datetime.fromtimestamp(t, timezone.utc)
    path = Path(root or TOTALS_DIR) / f"{dt:%Y-%m}.csv"
    path.parent.mkdir(parents=True, exist_ok=True)
    new = not path.exists()
    with path.open("a", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        if new:
            w.writerow(["utc", "account", "sum_view_count", "public_videos", "followers"])
        w.writerow([dt.strftime("%Y-%m-%dT%H:%M:%SZ"), account_id, views_sum, n_videos,
                    "" if followers is None else followers])
