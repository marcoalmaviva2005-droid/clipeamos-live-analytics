"""Prueba de extremo a extremo del recolector con la API de TikTok simulada."""
import json

from cryptography.fernet import Fernet

from collector import collect, storage, tiktok, tokens


def setup(tmp_path, monkeypatch):
    cfg = tmp_path / "accounts.json"
    cfg.write_text(json.dumps({"accounts": [{"id": "a", "name": "A"}, {"id": "b", "name": "B"}]}))
    monkeypatch.setattr(storage, "CONFIG_FILE", cfg)
    monkeypatch.setattr(storage, "STATE_FILE", tmp_path / "state.json")
    monkeypatch.setattr(storage, "FEED_FILE", tmp_path / "feed.json")
    monkeypatch.setattr(storage, "TOTALS_DIR", tmp_path / "totals")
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


def test_collect_rotates_token_and_survives_failures(tmp_path, monkeypatch):
    key = setup(tmp_path, monkeypatch)

    def fake_refresh(ck, cs, rt):
        if rt == "rb":
            raise tiktok.TikTokError("invalid_grant")
        return {"access_token": "new", "refresh_token": "r2", "expires_at": 9e12}

    monkeypatch.setattr(tiktok, "refresh", fake_refresh)
    monkeypatch.setattr(tiktok, "user_info", lambda t: {"username": "aa", "follower_count": 5})
    monkeypatch.setattr(tiktok, "list_videos", lambda t: {"v1": (100, 1), "v2": (50, 2)})

    assert collect.main() == 0
    store = tokens.load_tokens(key)
    assert store["a"]["refresh_token"] == "r2"        # token rotado guardado (gana sobre el de main)
    assert (tmp_path / "runtime-tokens.enc").exists()
    feed = json.loads((tmp_path / "feed.json").read_text(encoding="utf-8"))
    a, b = feed["accounts"]
    assert a["handle"] == "@aa" and a["quality"] == "sin_datos" and a["public_videos"] == 2
    assert "Reautoriza" in b["error"]
    state = json.loads((tmp_path / "state.json").read_text())
    assert state["accounts"]["a"]["snapshots"][0]["v"] == {"v1": 100, "v2": 50}
