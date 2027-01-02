from zoneinfo import ZoneInfo

from collector.storage import day_start
from collector.radar import build_radar, gained, last_gain, save_covers, views_at

H = 3600
T = 1_797_000_000


def pts(*pairs):
    return [[T + int(h * H), v, 0, 0, 0] for h, v in pairs]


def test_views_at_interpolates_and_is_zero_before_publishing():
    p = pts((1, 100), (3, 300))
    assert views_at(T, p, T - 5) == 0
    assert views_at(T, p, T + 2 * H) == 200
    assert views_at(T, p, T + 9 * H) == 300


def test_last_gain_uses_a_real_reading_at_least_45_min_older():
    assert last_gain(T, pts((1, 100), (2, 150), (2.2, 160))) == (60, 72)
    assert last_gain(T, pts((0.5, 40))) == (40, 30)
    assert last_gain(T - 90 * H, pts((0, 5000))) == (0, 0)


def test_gained_never_counts_views_from_before_tracking():
    assert gained(T - 90 * H, pts((0, 5000), (1, 5100)), T - 10 * H) == 100


def test_radar_lists_every_video_except_deleted_sorted_by_pace():
    cfg = {"timezone": "Europe/Madrid", "accounts": [{"id": "a", "name": "A"}]}
    recs = {str(i): {"created": T, "points": pts((1, 10), (2, 10 + i))} for i in range(6)}
    recs["5"]["gone"] = T
    r = build_radar(cfg, [{"accounts": {"a": recs}}], {"accounts": {}}, T + 2 * H)
    assert [v["id"] for v in r["videos"]] == ["4", "3", "2", "1", "0"]
    assert all(len(v["curve"]) == 24 and sum(v["curve"]) == v["views"] for v in r["videos"])
    assert r["total"]["videos"] == 5


def test_videos_outside_campaigns_are_listed_but_do_not_add_up():
    cfg = {"timezone": "Europe/Madrid", "not_campaign": ["cruzcafune"], "accounts": [{"id": "a", "name": "A"}]}
    recs = {"si": {"created": T, "title": "#sharapova", "points": pts((1, 100))},
            "no": {"created": T, "title": "#CruzCafune #lyrics", "points": pts((1, 9000))}}
    r = build_radar(cfg, [{"accounts": {"a": recs}}], {"accounts": {}}, T + H)
    assert {v["id"]: v["campaign"] for v in r["videos"]} == {"si": True, "no": False}
    assert (r["total"]["views"], r["total"]["day"], r["total"]["videos"]) == (100, 100, 1)


def test_marks_are_the_views_at_the_start_of_each_day():
    cfg = {"timezone": "Europe/Madrid", "accounts": [{"id": "a", "name": "A"}]}
    mid = day_start(T, ZoneInfo("Europe/Madrid"))
    p = [[mid - 2 * H, 100, 0, 0, 0], [mid, 300, 0, 0, 0], [mid + H, 450, 0, 0, 0]]
    recs = {"x": {"created": mid - 5 * H, "points": p}}
    v = build_radar(cfg, [{"accounts": {"a": recs}}], {"accounts": {}}, mid + H)["videos"][0]
    assert v["marks"] == [0, 0, 0, 0, 0, 0, 300] and v["today"] == 150


def test_covers_failure_is_harmless_and_old_ones_go(tmp_path):
    (tmp_path / "old.jpg").write_bytes(b"x")
    assert save_covers({"n": "file:///no/existe"}, ["n"], tmp_path, lambda m: None) == set()
    assert not (tmp_path / "old.jpg").exists()


def test_account_that_only_grows_since_a_moment():
    cfg = {"timezone": "Europe/Madrid", "accounts": [{"id": "a", "name": "A"}, {"id": "b", "name": "B"}],
           "not_campaign_since": {"a": T}}
    rec = lambda c: {"created": c, "points": pts((c, 0), (T + 3 * H, 100))}
    days = [{"accounts": {"a": {"antes": rec(T - H), "uno": rec(T + 60), "dos": rec(T + H)}, "b": {"b1": rec(T + 60)}}}]
    r = build_radar(cfg, days, {"accounts": {}}, T + 3 * H)
    assert {v["id"] for v in r["videos"] if not v["campaign"]} == {"uno", "dos"}
    assert r["total"]["videos"] == 2


def test_next_video_of_an_account_is_not_campaign():
    cfg = {"timezone": "Europe/Madrid", "accounts": [{"id": "a", "name": "A"}, {"id": "b", "name": "B"}],
           "not_campaign_next": [{"account": "a", "after": T}]}
    rec = lambda c: {"created": c, "points": pts((c, 0), (T + 3 * H, 100))}
    days = [{"accounts": {"a": {"antes": rec(T - H), "este": rec(T + 60), "otro": rec(T + H)}, "b": {"b1": rec(T + 60)}}}]
    r = build_radar(cfg, days, {"accounts": {}}, T + 3 * H)
    assert {v["id"] for v in r["videos"] if not v["campaign"]} == {"este"}
