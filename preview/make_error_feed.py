"""Feed SIMULADO de casos limite para la vista previa: cuenta sin autorizar, cuenta sin
publicaciones, cuenta con 4 publicaciones (una borrada). Uso: python preview/make_error_feed.py"""
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from collector import storage  # noqa: E402
from collector.feed import build_feed  # noqa: E402

cfg = storage.load_config()
now = int(time.time())
start = storage.day_start(now, storage.tz(cfg))
mk = lambda h, v, gone=False: dict({"created": min(now - 60, start + int(h * 3600)), "points": [[now, v, 0, 0, 0]]},
                                   **({"gone": now} if gone else {}))
day = {"date": storage.day_of(now, storage.tz(cfg)), "accounts": {
    "influenciados": {"a": mk(8, 25300), "b": mk(11, 9999, gone=True), "c": mk(15, 10000), "d": mk(20, 312)},
}}
state = {"accounts": {"influenciados": {"measured_at": now}, "redsound": {"measured_at": now}}}
feed = build_feed(cfg, day, state, now, {"almaviva": "Reautoriza la cuenta"}, simulated=True)
storage.write_json(ROOT / "preview" / "feed-errores.json", feed)
print("preview/feed-errores.json escrito")
