"""DATOS SIMULADOS para probar la interfaz antes de conectar TikTok.

Genera 30 h de instantaneas horarias ficticias (con retrasos de cron, un video
nuevo y un video borrado) y escribe public/clipeamos.json con "simulated": true.
El widget muestra entonces la etiqueta SIMULADO.

Uso:  python -m collector.simulate
"""
from __future__ import annotations

import random
import time

from . import storage
from .feed import build_feed

PROFILES = {0: (180, 9000), 1: (110, 4200), 2: (60, 1500)}  # (videos, vistas/h base)


def simulate(cfg, now=None, seed=7):
    rng = random.Random(seed)
    now = now or int(time.time())
    state = {"schema": 1, "accounts": {}}
    enabled = [a for a in cfg["accounts"] if a.get("enabled", True)]
    for idx, acc in enumerate(enabled):
        n, rate = PROFILES.get(idx % 3)
        videos = {}
        for i in range(n):
            age_days = rng.uniform(1, 400)
            videos[f"{acc['id']}-{i}"] = [rng.randint(500, 400000), int(now - age_days * 86400),
                                          rate * rng.paretovariate(1.6) / n]
        acc_state = state["accounts"].setdefault(acc["id"], {})
        acc_state["info"] = {"display_name": acc["name"], "follower_count": rng.randint(2000, 90000)}
        for h in range(30, -1, -1):
            t = now - h * 3600 + rng.randint(0, 600)  # GitHub Actions llega con retraso variable
            if t > now:
                t = now
            if idx == 0 and h == 9:   # video nuevo
                videos[f"{acc['id']}-new"] = [0, t - 900, rate * 0.6]
            if idx == 1 and h == 5:   # video borrado por el autor
                videos.pop(f"{acc['id']}-3", None)
            hour_local = time.gmtime(t).tm_hour + 1
            daily = 0.35 + 0.65 * max(0.0, 1 - abs(hour_local - 21) / 12)
            for v in videos.values():
                v[0] += int(v[2] * daily * rng.uniform(0.7, 1.3))
            storage.add_snapshot(acc_state, t, {vid: (v[0], v[1]) for vid, v in videos.items()})
        storage.prune(acc_state, now)
    return state, now


def main():
    cfg = storage.load_config()
    state, now = simulate(cfg)
    feed = build_feed(cfg, state, now, simulated=True)
    storage.write_json(storage.FEED_FILE, feed)
    print("SIMULADO -> public/clipeamos.json  total 24h:", feed["total"])


if __name__ == "__main__":
    main()
