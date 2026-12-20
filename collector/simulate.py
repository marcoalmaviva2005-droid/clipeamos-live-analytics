"""DATOS SIMULADOS para probar la interfaz antes de conectar TikTok.

Genera un dia ficticio (hoy, hora de Madrid): INFLUENCIADOS con 3 videos (uno pasa de 10.000),
REDSOUND con 2 y ALMAVIVA con 1. El feed sale con simulated=true y el widget muestra SIMULADO.

Uso:  python -m collector.simulate [salida.json]
"""
from __future__ import annotations

import sys
import time

from . import storage
from .feed import build_feed

PLAN = {  # horas de publicacion (desde medianoche) y vistas actuales
    "influenciados": [(9.5, 14820), (14.0, 6210), (19.25, 1180)],
    "redsound": [(10.0, 8930), (16.5, 2475)],
    "almaviva": [(12.0, 10460)],
}


def fake_day(cfg, now):
    zone = storage.tz(cfg)
    start = storage.day_start(now, zone)
    day = {"date": storage.day_of(now, zone), "accounts": {}}
    for aid, vids in PLAN.items():
        acc = day["accounts"].setdefault(aid, {})
        for i, (h, views) in enumerate(vids):
            created = start + int(h * 3600)
            if created > now:  # que no haya publicaciones "del futuro"
                created = now - (len(vids) - i) * 1800
            acc[f"sim-{aid}-{i}"] = {"created": created, "title": "SIMULADO", "url": "",
                                    "points": [[now - 600, views, 0, 0, 0]]}
    return day


def main(out=None):
    cfg = storage.load_config()
    now = int(time.time())
    state = {"accounts": {a["id"]: {"measured_at": now - 600} for a in cfg["accounts"]}}
    feed = build_feed(cfg, fake_day(cfg, now), state, now, {}, simulated=True)
    storage.write_json(out or storage.FEED_FILE, feed)
    print(f"Feed SIMULADO escrito: {feed['total']['views']} vistas, "
          f"{feed['total']['posted']}/{feed['total']['goal']} videos")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else None)
