"""Genera preview/feed-errores.json (SIMULADO): historial corto, cuenta sin autorizar y dato antiguo."""
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from collector import storage  # noqa: E402
from collector.feed import build_feed  # noqa: E402

now = int(time.time())
cfg = storage.load_config()
ids = [a["id"] for a in cfg["accounts"]]
state = {"accounts": {
    ids[0]: {"created": {"a": now - 9e6}, "snapshots": [
        {"t": now - 6 * 3600, "ok": True, "v": {"a": 1000}}, {"t": now - 60, "ok": True, "v": {"a": 18450}}]},
    ids[2]: {"created": {"a": now - 9e6}, "snapshots": [
        {"t": now - 28 * 3600, "ok": True, "v": {"a": 0}}, {"t": now - 4 * 3600, "ok": True, "v": {"a": 7310}}]},
}}
feed = build_feed(cfg, state, now, errors={ids[1]: "Cuenta sin autorizar (ejecuta tools/authorize.py)"}, simulated=True)
storage.write_json(Path(__file__).parent / "feed-errores.json", feed)
print(feed["total"])
