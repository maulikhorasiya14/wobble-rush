# Architecture

**Python owns the rules; JavaScript plays the game.** The Flask server provides the level
layouts and physics numbers (`/api/levels`). The browser runs the moment-to-moment
simulation with them and draws it in 3D, or in 2D when WebGL isn't available.

**Single player** runs entirely in the browser. The server checks each result before it
counts toward XP or records.

**Multiplayer** rooms live on the server, which also runs the show:

- Each player moves their own character in their own browser, so controls respond
  instantly, and reports its position. The server rejects impossible moves.
- Bots, obstacles and rules run on the server, using the same JavaScript files in an
  embedded V8 engine. Without `mini-racer`, the room host's browser runs them instead.
- Players receive 30 snapshots a second and play them back smoothly.
- If a connection drops, the player's place is held for 20 seconds.

**Players** are stored in SQLite. Each browser gets an identity in an HttpOnly cookie, and
a recovery code moves progress to another device.

## Code layout

```
run.py, wsgi.py          Start the game locally / in production
game/
  __init__.py            Flask app factory
  routes.py              Game page and JSON API
  levels.py              Levels, physics and the show format
  courses.py             Race courses, built from sections
  rules.py               Result validation, scoring and personal bests
  progression.py         XP, cosmetics and challenges
  anticheat.py           Is this movement possible?
  multiplayer.py         Rooms and the multiplayer show (WebSocket)
  simhost.py             Runs multiplayer rounds in embedded V8
  directory.py           Room codes shared between server processes (Redis)
  db.py, identity.py     Player database and device identity
  storage.py             Profile format; imports old save files
  analytics.py           Anonymous analytics and crash reports
  ratelimit.py           Limits for abuse-prone endpoints
  templates/             HTML pages
  static/i18n/           Translations
  static/vendor/         three.js and the Fredoka font
  static/js/
    main.js              Game flow, menus and HUD
    world.js             Physics, obstacles and round rules
    bots.js              Computer players
    render3d.js          3D renderer (scenery.js, cosmetics3d.js: worlds and outfits)
    render.js            2D fallback renderer
    mp.js, netsync.js    Multiplayer screens; smooth playback of other players
    roundhost.js         Runs a multiplayer round (hostworker.js: browser fallback)
    progress.js          Locker, challenges and XP
    input.js, touch.js   Keyboard, mouse and gamepad; on-screen controls
    sfx.js, music.js     Sound effects and music
tests/                   pytest suite, including real-browser tests
deploy/                  nginx and systemd configuration
```

## API

| Method | Path | Purpose |
|---|---|---|
| GET | `/api/levels` | All game data: levels, physics and show format |
| GET | `/api/profile` | Name, colour, stats and personal bests |
| POST | `/api/profile` | Update `name` or `color` |
| POST | `/api/profile/tutorial` | Mark the tutorial done and record its time |
| POST | `/api/profile/reset` | Clear stats and personal bests |
| POST | `/api/show` | Start a random show |
| POST | `/api/round` | Save one finished round |
| POST | `/api/results` | Submit a finished show |
| POST | `/api/equip`, `/api/emotes` | Wear a cosmetic; choose emotes |
| POST | `/api/account/code`, `/api/account/restore` | Get or use a recovery code |
| POST | `/api/rooms/new`, `/api/quickplay` | Reserve a room code; find a Quick Play room |
| POST | `/api/events` | Anonymous analytics events |
| GET | `/admin/stats` | Analytics dashboard (needs `WOBBLE_ADMIN_TOKEN`) |
| WS | `/ws?room=CODE` | Multiplayer messages (see `game/multiplayer.py`) |

## Local settings

Environment variables for `python run.py`. Production settings are in [DEPLOY.md](../DEPLOY.md).

| Variable | Effect |
|---|---|
| `WOBBLE_PORT` | Port to use (default 5000) |
| `WOBBLE_HOST=127.0.0.1` | Only this computer can connect |
| `WOBBLE_NO_BROWSER=1` | Don't open a browser tab |
| `WOBBLE_RELOAD=1` | Restart when files change (this ends any running rooms) |
