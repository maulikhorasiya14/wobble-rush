import pytest

from game import create_app
from game.db import Database


@pytest.fixture
def save_path(tmp_path):
    """Where an old-style JSON save file would be (imported into the database once)."""
    return str(tmp_path / "save.json")


@pytest.fixture
def app(save_path, tmp_path):
    return create_app({"TESTING": True, "SAVE_PATH": save_path, "DATABASE": str(tmp_path / "wobble.db")})


@pytest.fixture
def client(app):
    return app.test_client()


@pytest.fixture
def db():
    return Database(":memory:")
