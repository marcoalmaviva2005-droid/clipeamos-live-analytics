"""Pruebas del recolector con la API de TikTok simulada."""
import json
from datetime import datetime
from zoneinfo import ZoneInfo

from cryptography.fernet import Fernet

from collector import collect, storage, tiktok, tokens
from collector.feed import build_feed

MAD = ZoneInfo("Europe/Madrid")


def ts(y, m, d, h, mi=0):
    return int(datetime(y, m, d, h, mi, tzinfo=MAD).timestamp())


def vid(created, views):
    return {"created": created, "views": views, "likes": 1, "comments": 0, "shares": 0, "title": "t", "url": "u"}


def setup(tmp_path, monkeypatch):
    cfg = tmp_path / "accounts.json"
    cfg.write_text(json.dumps({"timezone": "Europe/Madrid", "daily_goal": 3, "milestone": 10000,
                               "accounts": [{"id": "a", "name": "A"}, {"id": "b", "name": "B"}]}))
    monkeypatch.setattr(storage, "CONFIG_FILE", cfg)
    monkeypatch.setattr(storage, "STATE_FILE", tmp_path / "state.json")
    monkeypatch.setattr(storage, "FEED_FILE", tmp_path / "feed.json")
    monkeypatch.setattr(storage, "DAYS_DIR", tmp_path / "days")
    monkeypatch.setattr(tokens, "TOKENS_FILE", tmp_path / "tokens.enc")
    monkeypatch.setattr(tokens, "RUNTIME_TOKENS_FILE", tmp_path / "runtime-tokens.enc")
    key = Fernet.generate_key()
    monkeypatch.setenv("CLIPEAMOS_TOKENS_KEY", key.decode())
    monkeypatch.setenv("TIKTOK_CLIENT_KEY", "k")
    monkeypatch.setenv("TIKTOK_CLIENT_SECRET", "s")
    tokens.save_tokens(key, {
        "a": {"access_token": "old", "refresh_token": "r1", "expires_at": 0},
        "b": {"access_token": "x", "refresh_token": "rb", "expires_at": 0},
    })
    return key


def test_collect_counts_only_today_and_rotates_token(tmp_path, monkeypatch):
    key = setup(tmp_path, monkeypatch)
    now = int(datetime.now(MAD).timestamp())
    start = storage.day_start(now, MAD)

    def fake_refresh(ck, cs, rt):
        if rt == "rb":
            raise tiktok.TikTokError("invalid_grant")
        return {"access_token": "new", "refresh_token": "r2", "expires_at": 9e12}

    monkeypatch.setattr(tiktok, "refresh", fake_refresh)
    monkeypatch.setattr(tiktok, "user_info", lambda t: {"username": "aa"})
    monkeypatch.setattr(tiktok, "recent_videos", lambda t, since: {
        "hoy1": vid(start + 60, 12000),          # hoy, pasa del hito
        "ayer": vid(start - 3600, 50000),        # ayer: NO cuenta hoy
    })

    assert collect.main() == 0
    assert tokens.load_tokens(key)["a"]["refresh_token"] == "r2"   # token rotado guardado
    feed = json.loads((tmp_path / "feed.json").read_text(encoding="utf-8"))
    a, b = feed["accounts"]
    assert a["views"] == 12000 and a["posted"] == 1 and a["goal"] == 3
    assert a["videos"][0]["hit"] is True
    assert b["error"] == "Reautoriza la cuenta" and b["posted"] == 0
    assert feed["total"] == {"views": 12000, "posted": 1, "goal": 6, "complete": False}
    # el video de ayer queda guardado en el archivo de ayer (historial)
    yesterday = storage.day_of(start - 3600, MAD)
    hist = json.loads((tmp_path / "days" / f"{yesterday}.json").read_text(encoding="utf-8"))
    assert hist["accounts"]["a"]["ayer"]["points"][0][1] == 50000


def test_midnight_starts_new_day_and_marks_deleted(tmp_path):
    days = storage.Days(tmp_path)
    since = ts(2026, 12, 14, 0)
    # 23:30 del dia 20: dos videos
    days.record(MAD, "a", ts(2026, 12, 20, 23, 30), {"v1": vid(ts(2026, 12, 20, 9), 500),
                                                     "v2": vid(ts(2026, 12, 20, 21), 90)}, since)
    # 00:30 del dia 21: v2 ha desaparecido (borrado u oculto) y hay uno nuevo
    days.record(MAD, "a", ts(2026, 12, 21, 0, 30), {"v1": vid(ts(2026, 12, 20, 9), 520),
                                                    "v3": vid(ts(2026, 12, 21, 0, 10), 7)}, since)
    d20, d21 = days.get("2026-12-20"), days.get("2026-12-21")
    assert [p[1] for p in d20["accounts"]["a"]["v1"]["points"]] == [500, 520]  # sigue midiendose
    assert "gone" in d20["accounts"]["a"]["v2"]
    assert list(d21["accounts"]["a"]) == ["v3"]

    cfg = {"timezone": "Europe/Madrid", "daily_goal": 3, "milestone": 10000,
           "accounts": [{"id": "a", "name": "A"}]}
    state = {"accounts": {"a": {"measured_at": ts(2026, 12, 21, 0, 30)}}}
    feed = build_feed(cfg, d21, state, ts(2026, 12, 21, 0, 31), {})
    acc = feed["accounts"][0]
    assert feed["date"] == "2026-12-21" and acc["views"] == 7 and acc["posted"] == 1
    assert acc["videos"][0]["time"] == "00:10" and acc["videos"][0]["hit"] is False
    assert feed["total"]["complete"] is True


def test_dst_change_does_not_skip_days(tmp_path):
    days = storage.Days(tmp_path)
    created = ts(2026, 3, 29, 12)  # domingo del cambio de hora (dia de 23 h)
    days.record(MAD, "a", ts(2026, 3, 29, 13), {"x": vid(created, 1)}, ts(2026, 3, 28, 23, 30))
    days.record(MAD, "a", ts(2026, 3, 30, 1), {}, ts(2026, 3, 28, 23, 30))
    assert "gone" in days.get("2026-03-29")["accounts"]["a"]["x"]


def test_only_first_three_videos_of_the_day_count(tmp_path, monkeypatch):
    setup(tmp_path, monkeypatch)
    cfg = storage.load_config()
    start = ts(2026, 12, 21, 0)
    recs = {f"v{i}": {"created": start + 3600 * (i + 1), "points": [[start, 1000 * (i + 1), 0, 0, 0]]} for i in range(5)}
    day = {"date": "2026-12-21", "accounts": {"a": recs, "b": {}}}
    state = {"accounts": {"a": {"measured_at": start + 20000}, "b": {}}}
    feed = build_feed(cfg, day, state, start + 20000, {})
    a = feed["accounts"][0]
    assert [v["id"] for v in a["videos"]] == ["v0", "v1", "v2"]
    assert a["posted"] == 3 and a["views"] == 6000
    assert feed["total"]["views"] == 6000


def test_deleted_and_excluded_videos_free_their_slot(tmp_path, monkeypatch):
    setup(tmp_path, monkeypatch)
    cfg = dict(storage.load_config(), exclude={"2026-12-22": ["v2"]})
    start = ts(2026, 12, 22, 0)
    recs = {f"v{i}": {"created": start + 3600 * (i + 1), "points": [[start, 1000 * (i + 1), 0, 0, 0]]} for i in range(5)}
    recs["v0"]["gone"] = start + 9000
    day = {"date": "2026-12-22", "accounts": {"a": recs}}
    state = {"accounts": {"a": {"measured_at": start + 20000}}}
    a = build_feed(cfg, day, state, start + 20000, {})["accounts"][0]
    assert [v["id"] for v in a["videos"]] == ["v1", "v3", "v4"]
    assert a["views"] == 2000 + 4000 + 5000
