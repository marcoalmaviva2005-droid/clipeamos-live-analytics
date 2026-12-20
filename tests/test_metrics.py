from collector.feed import build_feed
from collector.metrics import delta_between, hourly_series, rolling_24h

H = 3600
T0 = 1_800_000_000


def snap(t, v, ok=True):
    return {"t": t, "ok": ok, "v": v}


def test_old_videos_count():
    created = {"a": T0 - 400 * 86400, "b": T0 - 10 * 86400}
    s = [snap(T0, {"a": 1000, "b": 50}), snap(T0 + 24 * H, {"a": 1600, "b": 80})]
    r = rolling_24h(s, created)
    assert r["views"] == 630 and r["quality"] == "exacta" and r["window_minutes"] == 1440


def test_new_video_counts_fully():
    created = {"a": T0 - 86400, "n": T0 + 5 * H}
    s = [snap(T0, {"a": 10}), snap(T0 + 24 * H, {"a": 20, "n": 300})]
    r = rolling_24h(s, created)
    assert r["views"] == 310 and r["quality"] == "exacta" and r["new_videos"] == 1


def test_deleted_and_negative_are_flagged():
    created = {"a": T0 - 86400, "b": T0 - 86400}
    s = [snap(T0, {"a": 100, "b": 500}), snap(T0 + 24 * H, {"a": 90})]
    r = rolling_24h(s, created)
    assert r["views"] == 0 and r["quality"] == "aprox"
    assert len(r["notes"]) == 2


def test_unknown_old_video_not_added():
    created = {"a": T0 - 86400, "x": T0 - 50 * 86400}
    d = delta_between(snap(T0, {"a": 1}), snap(T0 + H, {"a": 2, "x": 9999}), created)
    assert d["views"] == 1 and d["unknown_videos"] == 1


def test_picks_snapshot_closest_to_24h_and_ignores_incomplete():
    created = {"a": 0}
    s = [snap(T0, {"a": 0}), snap(T0 + 30 * 60, {"a": 50}, ok=False), snap(T0 + 60 * 60, {"a": 100}),
         snap(T0 + 25 * H, {"a": 1000})]
    r = rolling_24h(s, created)
    assert r["baseline_at"] == T0 + H and r["views"] == 900


def test_short_history_is_partial():
    s = [snap(T0, {"a": 0}), snap(T0 + 6 * H, {"a": 60})]
    r = rolling_24h(s, {"a": 0})
    assert r["quality"] == "parcial" and r["views"] == 60


def test_single_snapshot_has_no_value():
    r = rolling_24h([snap(T0, {"a": 0})], {})
    assert r["views"] is None and r["quality"] == "sin_datos"


def test_slightly_off_window_is_approx():
    s = [snap(T0, {"a": 0}), snap(T0 + 25 * H, {"a": 10})]
    assert rolling_24h(s, {"a": 0})["quality"] == "aprox"


def test_hourly_series():
    s = [snap(T0 + i * H, {"a": i * 10}) for i in range(5)]
    out = hourly_series(s, {"a": 0}, T0 + 4 * H)
    assert sum(out.values()) == 40


def test_feed_total_and_missing_account():
    cfg = {"accounts": [{"id": "x", "name": "X"}, {"id": "y", "name": "Y"}]}
    state = {"accounts": {"x": {"created": {"a": 0},
                                "snapshots": [snap(T0, {"a": 0}), snap(T0 + 24 * H, {"a": 77})]}}}
    f = build_feed(cfg, state, T0 + 24 * H + 60, errors={"y": "sin autorizar"})
    assert f["total"]["views"] == 77 and f["total"]["quality"] == "parcial"
    assert f["accounts"][1]["error"] == "sin autorizar" and f["accounts"][1]["views"] is None
