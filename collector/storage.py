"""Almacenamiento en el propio repositorio (gratuito; rama 'data').

data/days/AAAA-MM-DD.json  un archivo por dia (hora de Madrid) con los videos publicados ese dia
                           y la evolucion de sus contadores, hora a hora. Es el historial permanente.
data/state.json            datos de perfil y hora de la ultima lectura de cada cuenta
public/clipeamos.json      salida que lee el widget
"""
from __future__ import annotations

import json
from datetime import date as date_cls, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent.parent
STATE_FILE = ROOT / "data" / "state.json"
DAYS_DIR = ROOT / "data" / "days"
FEED_FILE = ROOT / "public" / "clipeamos.json"
CONFIG_FILE = ROOT / "config" / "accounts.json"
TRACK_DAYS = 7  # cada video se sigue midiendo 7 dias despues de publicarse (para analisis)


def load_config(path=None) -> dict:
    cfg = json.loads(Path(path or CONFIG_FILE).read_text(encoding="utf-8"))
    ids = [a["id"] for a in cfg["accounts"]]
    if len(ids) != len(set(ids)):
        raise ValueError("IDs de cuenta repetidos en config/accounts.json")
    cfg.setdefault("timezone", "Europe/Madrid")
    cfg.setdefault("daily_goal", 3)
    cfg.setdefault("milestone", 10000)
    return cfg


def tz(cfg) -> ZoneInfo:
    return ZoneInfo(cfg["timezone"])


def day_of(ts: int, zone: ZoneInfo) -> str:
    return datetime.fromtimestamp(ts, zone).strftime("%Y-%m-%d")


def day_start(ts: int, zone: ZoneInfo) -> int:
    d = datetime.fromtimestamp(ts, zone)
    return int(d.replace(hour=0, minute=0, second=0, microsecond=0).timestamp())


def read_json(path, default):
    path = Path(path)
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else default


def write_json(path, obj, compact=False):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    if compact:
        tmp.write_text(json.dumps(obj, separators=(",", ":"), sort_keys=True, ensure_ascii=False), encoding="utf-8")
    else:
        tmp.write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(path)


def load_state(path=None) -> dict:
    return read_json(path or STATE_FILE, {"schema": 2, "accounts": {}})


class Days:
    """Cache de archivos diarios; solo se reescriben los que cambian."""

    def __init__(self, root=None):
        self.root = Path(root or DAYS_DIR)
        self.cache, self.dirty = {}, set()

    def get(self, date: str) -> dict:
        if date not in self.cache:
            self.cache[date] = read_json(self.root / f"{date}.json", {"date": date, "accounts": {}})
        return self.cache[date]

    def record(self, zone, aid: str, t: int, videos: dict, since_ts: int) -> None:
        """Anota una lectura COMPLETA de los videos publicados desde since_ts."""
        for vid, v in videos.items():
            day = self.get(day_of(v["created"], zone))
            rec = day["accounts"].setdefault(aid, {}).setdefault(vid, {"created": v["created"]})
            rec.update(title=v["title"], url=v["url"])
            rec.pop("gone", None)
            pts = rec.setdefault("points", [])
            pts.append([t, v["views"], v["likes"], v["comments"], v["shares"]])
            self.dirty.add(day["date"])
        # Videos seguidos que ya no aparecen en la lista publica: borrados u ocultos.
        d = date_cls.fromisoformat(day_of(since_ts, zone))
        last = date_cls.fromisoformat(day_of(t, zone))
        while d <= last:
            date = d.isoformat()
            day = self.get(date)
            for vid, rec in day["accounts"].get(aid, {}).items():
                if rec["created"] >= since_ts and vid not in videos and "gone" not in rec:
                    rec["gone"] = t
                    self.dirty.add(date)
            d += timedelta(days=1)

    def save(self) -> None:
        for date in self.dirty:
            write_json(self.root / f"{date}.json", self.cache[date], compact=True)
        self.dirty.clear()
