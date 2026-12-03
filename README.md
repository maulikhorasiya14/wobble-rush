# Wobble Rush

[![Tests](https://github.com/maulikhorasiya14/wobble-rush/actions/workflows/tests.yml/badge.svg)](https://github.com/maulikhorasiya14/wobble-rush/actions/workflows/tests.yml)

An original 3D obstacle-course party game that runs in your browser. Race, survive and
wobble through knockout rounds against 11 computer players, or **up to 20 friends**
with a 4-letter room code. Last one standing takes the crown.

[![Gameplay: Hammer Hall, Tile Panic and Pinball Pit](docs/demo.webp)](https://github.com/maulikhorasiya14/wobble-rush/releases/latest)

**[▶ Watch the full demo video](https://github.com/maulikhorasiya14/wobble-rush/releases/latest)** (56 seconds, under *Assets*)

| | | |
|---|---|---|
| ![Characters running at swinging hammers](docs/screenshots/hammer-hall.jpg) **Hammer Hall** (race) | ![Hexagonal tiles crumbling underfoot](docs/screenshots/tile-panic.jpg) **Tile Panic** (survival) | ![A neon arena with bumpers and spinning bars](docs/screenshots/pinball-pit.jpg) **Pinball Pit** (final) |
| ![Main menu](docs/screenshots/menu.jpg) **Main menu** | ![A multiplayer lobby with a room code](docs/screenshots/multiplayer-lobby.jpg) **Multiplayer lobby** | ![The Locker, where you choose cosmetics](docs/screenshots/locker.jpg) **Locker** |

## Features

- **30 rounds in 7 themed worlds:** 15 races, 5 survival rounds, 5 party games and 5 finals, mixed into a new show every time
- **Multiplayer for up to 20:** private rooms, Quick Play matchmaking, bots to fill empty spots, and automatic reconnection
- **Progression:** XP, 50 levels, 45 cosmetics, and daily and weekly challenges
- **Plays anywhere:** keyboard and mouse, touch or gamepad; installable as an app
- **Accessible:** rebindable keys, reduced motion, larger text, and four languages
- **Fair play:** the server checks every move and result
- **All original:** characters, courses, music and sound effects are generated in code

## Quick start

You need Python 3.10 or newer and a modern browser.

```bash
git clone https://github.com/maulikhorasiya14/wobble-rush.git
cd wobble-rush
python3 -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python run.py
```

The game opens at http://127.0.0.1:5000. Press `Ctrl+C` in the terminal to stop it.

| Move | Jump | Dive | Camera |
|---|---|---|---|
| `W` `A` `S` `D` or arrow keys | `Space` | `Shift` | Mouse |

**To play with friends,** press **Friends** on the menu, create a room and share its code.
Everyone needs to be able to reach your computer: use the same network, a tunnel such as
ngrok, or a [public server](DEPLOY.md).

## Tech stack

| Layer | Technology |
|---|---|
| Server | Python, [Flask](https://flask.palletsprojects.com), WebSockets ([flask-sock](https://github.com/miguelgrinberg/flask-sock)), SQLite |
| Game | JavaScript with no framework or build step, [three.js](https://threejs.org) for 3D, Web Audio for sound |
| Multiplayer rounds | The game's own JavaScript, run on the server in embedded V8 ([mini-racer](https://github.com/bpcreech/PyMiniRacer)) |
| Production | Gunicorn, nginx, Redis, Docker |
| Quality | pytest, Playwright, Ruff, ESLint, GitHub Actions |

## Documentation

- **[Player guide](GUIDE.md):** controls, every round, scoring and tips
- **[Architecture](docs/ARCHITECTURE.md):** how it fits together, code layout and API
- **[Deployment](DEPLOY.md):** running a public server
- **[Contributing](CONTRIBUTING.md):** setup, tests and code style

## Third-party assets

- [three.js](https://github.com/mrdoob/three.js) r170, MIT ([license](game/static/vendor/three/LICENSE))
- [Fredoka](https://github.com/hafontia/Fredoka-One) font, SIL Open Font License ([license](game/static/vendor/fonts/OFL-LICENSE.txt))
