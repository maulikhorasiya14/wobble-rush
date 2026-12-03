import json
import os

from .conftest import honest_trace, play_round


def test_index_page(client):
    res = client.get("/")
    assert res.status_code == 200
    assert b"Wobble" in res.data and b"<canvas" in res.data


def test_static_scripts_served(client):
    for name in ("main", "world", "bots", "render", "render3d", "input", "api", "mp", "netsync", "hostworker", "sfx", "music"):
        assert client.get(f"/static/js/{name}.js").status_code == 200


def test_vendored_assets_served(client):
    """3D library and font ship with the game so it works offline."""
    assert client.get("/static/vendor/three/three.module.min.js").status_code == 200
    assert client.get("/static/vendor/fonts/fredoka-latin-600-normal.woff2").status_code == 200


def test_levels_endpoint(client):
    data = client.get("/api/levels").get_json()
    assert {"physics", "levels", "show", "palette", "bot_names"} <= data.keys()
    assert data["players"] == 12


def test_profile_update_and_validation(client):
    assert client.get("/api/profile").get_json()["tutorial_done"] is False
    res = client.post("/api/profile", json={"name": "  Ana   B ", "color": "#5b8cff"})
    assert res.get_json()["name"] == "Ana B"
    assert client.post("/api/profile", json={"color": "red"}).status_code == 400
    assert client.post("/api/profile", json={"name": "   "}).status_code == 400
    assert client.post("/api/profile", json={"name": 5}).status_code == 400
    assert client.get("/api/profile").get_json()["name"] == "Ana B"


def test_tutorial_marks_done(client):
    res = client.post("/api/profile/tutorial", json={"time": 41.5}).get_json()
    assert res["profile"]["tutorial_done"] is True and res["new_best"] is True
    assert client.post("/api/profile/tutorial", json={"time": 50}).get_json()["new_best"] is False
    assert client.post("/api/profile/tutorial", json={"time": "x"}).status_code == 400


def race_time(level_id):
    from game.levels import LEVELS
    lvl = LEVELS[level_id]
    return round((lvl["spawn"]["y"] - lvl["finish_y"]) / 230 + 1, 2) if lvl["type"] == "race" else 30.0


def test_results_flow_and_reset(client, clock):
    show = client.post("/api/show", json={"rounds": 3}).get_json()
    first = show["rounds"][0]["level"]
    res = play_round(client, clock, show, 0, race_time(first), True, place=3).get_json()
    assert res["verified"] is True and res["records"]
    second = show["rounds"][1]["level"]
    assert play_round(client, clock, show, 1, 12.0, False).get_json()["verified"] is True
    body = client.post("/api/results", json={"show_id": show["show_id"]}).get_json()
    assert body["won"] is False and body["score"] > 0 and body["verified"] is True
    assert body["profile"]["stats"]["shows_played"] == 1
    assert client.get("/api/profile").get_json()["personal_best"]["best_score"] == body["score"]
    reset = client.post("/api/profile/reset").get_json()
    assert reset["stats"]["shows_played"] == 0
    assert second  # (the show went on to its second round)


def test_shows_are_checked_round_by_round(client, clock):
    assert client.post("/api/show", json={"rounds": 7}).status_code == 400
    show = client.post("/api/show", json={"rounds": 4}).get_json()
    assert len(show["rounds"]) == 4 and show["rounds"][-1]["qualify"] == 1
    sid = show["show_id"]
    # Not finished yet.
    assert client.post("/api/results", json={"show_id": sid}).status_code == 400
    # Rounds come in order.
    assert play_round(client, clock, show, 1, 10, True).status_code == 400
    assert play_round(client, clock, show, 0, 90, False).get_json()["verified"] is True
    res = client.post("/api/results", json={"show_id": sid})
    assert res.status_code == 200 and res.get_json()["won"] is False
    # Each show can only be submitted once; nobody else's show can be used.
    assert client.post("/api/results", json={"show_id": sid}).status_code == 400
    assert client.post("/api/results", json={"show_id": "made-up"}).status_code == 400


def test_impossible_rounds_earn_nothing(client, clock):
    show = client.post("/api/show", json={"rounds": 3}).get_json()
    first = show["rounds"][0]["level"]
    # Finishing a race faster than anyone could.
    res = play_round(client, clock, show, 0, 3.0, True, place=1).get_json()
    assert res["verified"] is False and res["records"] == []
    assert client.get("/api/profile").get_json()["personal_best"]["levels"] == {}
    # The show goes on, but doesn't count.
    play_round(client, clock, show, 1, 20.0, False)
    body = client.post("/api/results", json={"show_id": show["show_id"]}).get_json()
    assert body["verified"] is False and body["profile"]["stats"]["shows_played"] == 0
    assert first


def test_round_time_must_fit_real_time(client, clock):
    show = client.post("/api/show", json={"rounds": 3}).get_json()
    level = show["rounds"][0]["level"]
    t = race_time(level)
    clock.advance(10)   # only 10 real seconds pass for a much longer race
    res = client.post("/api/round", json={"show_id": show["show_id"], "index": 0, "time": t, "qualified": True,
                                          "place": 2, "trace": honest_trace(level, t, True)}).get_json()
    assert res["verified"] is False


def test_rounds_without_a_trace_are_not_verified(client, clock):
    show = client.post("/api/show", json={"rounds": 3}).get_json()
    clock.advance(200)
    res = client.post("/api/round", json={"show_id": show["show_id"], "index": 0, "time": 100,
                                          "qualified": True}).get_json()
    assert res["verified"] is False


def test_new_shows_are_rate_limited(client):
    codes = [client.post("/api/show", json={"rounds": 3}).status_code for _ in range(12)]
    assert codes[:8] == [200] * 8 and 429 in codes


GUEST = {"REMOTE_ADDR": "192.168.1.7"}


def test_each_browser_gets_its_own_player(app):
    a, b = app.test_client(), app.test_client()
    res = a.get("/")
    cookie = res.headers.get("Set-Cookie", "")
    assert "wobble_device=" in cookie and "HttpOnly" in cookie
    a.post("/api/profile", json={"name": "Ana"})
    b.post("/api/profile", json={"name": "Bo"}, environ_base=GUEST)
    assert a.get("/api/profile").get_json()["name"] == "Ana"
    assert b.get("/api/profile", environ_base=GUEST).get_json()["name"] == "Bo"
    # The device cookie is only handed out once.
    assert "wobble_device=" not in a.get("/").headers.get("Set-Cookie", "")


def test_old_main_save_is_imported_once_for_this_computer(app, save_path):
    with open(save_path, "w") as fh:
        json.dump({"name": "Veteran", "stats": {"wins": 7}}, fh)
    local = app.test_client()
    assert local.get("/api/profile").get_json()["stats"]["wins"] == 7
    # A second browser on the same computer starts fresh: the file was already used.
    assert app.test_client().get("/api/profile").get_json()["name"] == "Player"
    # Friends on the network never get the host's save.
    with open(save_path, "w") as fh:
        json.dump({"name": "Veteran"}, fh)
    assert app.test_client().get("/api/profile", environ_base=GUEST).get_json()["name"] == "Player"


def test_old_guest_save_follows_its_cookie(app, save_path):
    gid = "a" * 32
    folder = os.path.join(os.path.dirname(save_path), "guests")
    os.makedirs(folder)
    with open(os.path.join(folder, f"{gid}.json"), "w") as fh:
        json.dump({"name": "Friend"}, fh)
    c = app.test_client()
    c.set_cookie("wobble_guest", gid)
    assert c.get("/api/profile", environ_base=GUEST).get_json()["name"] == "Friend"


def test_tunnelled_requests_dont_get_the_main_save(app, save_path):
    with open(save_path, "w") as fh:
        json.dump({"name": "Host"}, fh)
    proxied = app.test_client().get("/api/profile", headers={"X-Forwarded-For": "203.0.113.5"})
    assert proxied.get_json()["name"] == "Player"


def test_recovery_code_moves_progress_to_another_device(app):
    phone, laptop = app.test_client(), app.test_client()
    phone.post("/api/profile", json={"name": "Mover"})
    code = phone.post("/api/account/code").get_json()["code"]
    assert len(code) == 14 and code.count("-") == 2
    assert laptop.post("/api/account/restore", json={"code": "WRONG-CODE-0000"}).status_code == 400
    res = laptop.post("/api/account/restore", json={"code": code.lower().replace("-", " ")})
    assert res.status_code == 200 and res.get_json()["name"] == "Mover"
    assert laptop.get("/api/profile").get_json()["name"] == "Mover"
    # A new code replaces the old one.
    phone.post("/api/account/code")
    assert app.test_client().post("/api/account/restore", json={"code": code}).status_code == 400


def test_recovery_guessing_is_rate_limited(app):
    c = app.test_client()
    codes = [c.post("/api/account/restore", json={"code": "AAAA-BBBB-CCCC"}, environ_base={"REMOTE_ADDR": "10.9.9.9"}).status_code
             for _ in range(8)]
    assert codes[:5] == [400] * 5 and 429 in codes[5:]


def test_levels_include_multiplayer_options(client):
    mp = client.get("/api/levels").get_json()["multiplayer"]
    assert mp["max_players"] == 20 and mp["round_options"] == [1, 2, 3, 4, 5]


def test_round_bests_are_saved_straight_away(client, clock):
    show = client.post("/api/show", json={"rounds": 3}).get_json()
    level = show["rounds"][0]["level"]
    t = race_time(level)
    res = play_round(client, clock, show, 0, t, True, place=1).get_json()
    assert res["records"] and res["profile"]["personal_best"]["levels"][level]["best_time"] == t
    # Quitting now still leaves the best on record; a repeat is harmless.
    assert client.get("/api/profile").get_json()["personal_best"]["levels"][level]["best_time"] == t
    assert play_round(client, clock, show, 0, t, True).get_json()["records"] == []
    assert client.post("/api/round", json={"show_id": "nope", "index": 0, "time": 1, "qualified": True}).status_code == 400
    assert client.post("/api/round", json={"show_id": show["show_id"], "index": 9, "time": 1, "qualified": True}).status_code == 400


def test_security_headers(client):
    res = client.get("/")
    assert res.headers["X-Content-Type-Options"] == "nosniff"
    csp = res.headers["Content-Security-Policy"]
    assert "script-src 'self'" in csp and "frame-ancestors *" in csp, "game portals may embed the game"
    assert "X-Frame-Options" not in res.headers


def test_behind_a_proxy_cookies_are_secure(tmp_path, clock):
    from game import create_app
    app = create_app({"TESTING": True, "SAVE_PATH": str(tmp_path / "s.json"), "DATABASE": str(tmp_path / "w.db"),
                      "BEHIND_PROXY": True, "CLOCK": clock, "SERVER_SIM": False})
    res = app.test_client().get("/", headers={"X-Forwarded-Proto": "https", "X-Forwarded-For": "203.0.113.9"})
    assert "Secure" in res.headers["Set-Cookie"]
    assert res.headers["Strict-Transport-Security"].startswith("max-age=")


def test_installable_app_and_share_tags(client):
    page = client.get("/").get_data(as_text=True)
    assert 'rel="manifest"' in page and 'property="og:image"' in page and "http://localhost/static/icons/og-image.png" in page
    sw = client.get("/sw.js")
    assert sw.status_code == 200 and sw.headers["Service-Worker-Allowed"] == "/"
    manifest = client.get("/static/manifest.webmanifest").get_json(force=True)
    assert manifest["start_url"].startswith("/") and any(i.get("purpose") == "maskable" for i in manifest["icons"])
    for icon in manifest["icons"]:
        assert client.get(icon["src"]).status_code == 200
