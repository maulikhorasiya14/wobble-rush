import pytest

from game import create_app
from game.db import Database


@pytest.fixture
def save_path(tmp_path):
    """Where an old-style JSON save file would be (imported into the database once)."""
    return str(tmp_path / "save.json")


class Clock:
    """A clock tests can move forward (the server checks rounds against real time)."""

    def __init__(self):
        self.t = 1_000_000.0

    def __call__(self):
        return self.t

    def advance(self, seconds):
        self.t += seconds


@pytest.fixture
def clock():
    return Clock()


@pytest.fixture
def app(save_path, tmp_path, clock):
    return create_app({"TESTING": True, "SAVE_PATH": save_path, "DATABASE": str(tmp_path / "wobble.db"),
                       "CLOCK": clock, "SERVER_SIM": False})


@pytest.fixture
def client(app):
    return app.test_client()


@pytest.fixture
def db():
    return Database(":memory:")


def honest_trace(level_id, seconds, qualified):
    """A believable single-player run: up the course at running pace in a race,
    standing in the middle of the floor otherwise."""
    from game import anticheat
    from game.levels import LEVELS
    lvl = LEVELS[level_id]
    steps = int(seconds / anticheat.TRACE_EVERY) + 1
    if lvl["type"] == "race":
        s = lvl["spawn"]
        x, y0 = s["x"] + s["w"] / 2, s["y"] + s["h"] / 2
        y1 = lvl["finish_y"] - 20 if qualified else y0 - 200
        return [[min(seconds, i * anticheat.TRACE_EVERY), x, y0 + (y1 - y0) * min(1, i / (steps - 1)), 0, 0]
                for i in range(steps)]
    area = anticheat.standable(lvl)[0]
    x, y = (area[1], area[2]) if area[0] == "circle" else ((area[0] + area[2]) / 2, (area[1] + area[3]) / 2)
    return [[min(seconds, i * anticheat.TRACE_EVERY), x, y, 0, 0] for i in range(steps)]


def play_round(client, clock, show, index, seconds, qualified, place=None, trace=None):
    """Let ``seconds`` pass, then report the round like the browser does."""
    level = show["rounds"][index]["level"]
    clock.advance(seconds + 5)
    return client.post("/api/round", json={
        "show_id": show["show_id"], "index": index, "time": seconds, "qualified": qualified, "place": place,
        "trace": honest_trace(level, seconds, qualified) if trace is None else trace})
