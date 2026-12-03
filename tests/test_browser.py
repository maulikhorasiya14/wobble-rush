"""The game in a real browser: the page loads, the menus open and a round starts.

Needs Playwright (``pip install playwright && playwright install chromium``);
skipped without it.
"""
import os
import threading

import pytest

from game import create_app

playwright_api = pytest.importorskip("playwright.sync_api")
from werkzeug.serving import make_server  # noqa: E402 - only needed when Playwright is installed


@pytest.fixture
def url(tmp_path):
    app = create_app({"SAVE_PATH": str(tmp_path / "save.json"), "DATABASE": str(tmp_path / "wobble.db"),
                      "SERVER_SIM": False})
    server = make_server("127.0.0.1", 0, app, threaded=True)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    yield f"http://127.0.0.1:{server.server_port}"
    server.shutdown()
    thread.join()


def launch(chromium):
    """Playwright's own Chromium, or else the Chrome installed on this computer."""
    args = ["--use-angle=swiftshader", "--enable-unsafe-swiftshader"]   # 3D without a graphics card
    for channel in (None, "chrome"):
        try:
            return chromium.launch(channel=channel, args=args)
        except playwright_api.Error as exc:
            problem = exc.message.splitlines()[0]
    if os.environ.get("CI"):
        pytest.fail(f"no browser to test with: {problem}")
    pytest.skip(f"no browser to test with: {problem}")


@pytest.fixture
def page(url):
    with playwright_api.sync_playwright() as p:
        browser = launch(p.chromium)
        page = browser.new_page(viewport={"width": 960, "height": 540})
        page.set_default_timeout(30_000)
        page.problems = []
        page.on("pageerror", lambda e: page.problems.append(str(e)))
        page.goto(url)
        page.wait_for_selector("#screen-menu", state="visible")
        yield page
        browser.close()


def press(page, selector):
    """Click without waiting for the 3D scene to settle: software rendering is slow."""
    page.locator(selector).dispatch_event("click")


@pytest.mark.parametrize("button, screen", [("#btn-locker", "#screen-locker"), ("#btn-challenges", "#screen-challenges"),
                                            ("#btn-rounds", "#screen-rounds"), ("#btn-mp", "#screen-mp")])
def test_menu_screens_open(page, button, screen):
    press(page, button)
    page.wait_for_selector(screen, state="visible")
    assert page.problems == []


def test_tutorial_round_starts(page):
    press(page, "#btn-play")   # a first-time player is offered the tutorial
    page.wait_for_selector("#screen-first", state="visible")
    press(page, "#btn-first-tutorial")
    page.wait_for_selector("#screen-first", state="hidden")
    page.wait_for_selector("text=Practice Run", state="visible")
    page.keyboard.down("w")
    page.wait_for_timeout(1500)
    assert page.problems == []
