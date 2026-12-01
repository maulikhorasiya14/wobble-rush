"""The database: profiles, device tokens, recovery codes, concurrent updates."""
import threading

from game import storage
from game.db import Database


def test_new_player_has_default_profile(db):
    pid = db.new_player()
    assert db.load_profile(pid) == storage.DEFAULT_PROFILE
    assert db.load_profile("missing") == storage.DEFAULT_PROFILE


def test_device_tokens_are_stored_hashed(db):
    pid = db.new_player()
    token = db.new_device(pid)
    assert db.player_for_device(token) == pid
    assert db.player_for_device("nope") is None and db.player_for_device(None) is None
    stored = [r[0] for r in db.query("SELECT token_hash FROM devices")]
    assert token not in stored


def test_concurrent_updates_are_not_lost(tmp_path):
    db = Database(str(tmp_path / "w.db"))
    pid = db.new_player()

    def bump():
        for _ in range(25):
            db.update_profile(pid, lambda p: p["stats"].__setitem__("wins", p["stats"]["wins"] + 1))

    threads = [threading.Thread(target=bump) for _ in range(4)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert db.load_profile(pid)["stats"]["wins"] == 100


def test_failed_update_rolls_back(db):
    pid = db.new_player()

    def boom(p):
        p["name"] = "Half-done"
        raise RuntimeError

    try:
        db.update_profile(pid, boom)
    except RuntimeError:
        pass
    assert db.load_profile(pid)["name"] == "Player"
