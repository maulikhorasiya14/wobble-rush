# Deploying Wobble Rush

`python run.py` is for playing at home. For a public server, run the game
with **gunicorn** behind **nginx** (HTTPS and secure WebSockets), with
**Redis** so several game processes can share rooms.

```
 players ──HTTPS/WSS──▶ nginx ──▶ game process :8001 ─┐
                          │  └──▶ game process :8002 ─┼──▶ Redis (room codes, Quick Play)
                          │                           └──▶ SQLite data/wobble.db (players)
                          └── static files from disk
```

* **Rooms live in a game process's memory.** Every WebSocket carries its room
  code (`/ws?room=CODE`) and nginx hashes on it, so everyone in a room reaches
  the same process. Redis keeps codes unique across processes and lists the
  open Quick Play rooms on all of them.
* **Rounds run on the server**, in an embedded JavaScript engine (`mini-racer`):
  one process uses up to one core per few dozen rooms (about 5% of a core per
  20-player room). Size the machine for the busiest hour: e.g. 4 cores and 2–3
  processes for ~1,000 players at once.
* **Players** are stored in SQLite (WAL mode), which handles many processes on
  one machine. To run game processes on several machines, put the database on
  one of them behind an API or move to PostgreSQL (`game/db.py` is the only
  file that talks to the database).

## One machine (Ubuntu/Debian)

```bash
sudo apt install nginx redis-server python3-venv certbot python3-certbot-nginx
sudo useradd --system --home /opt/wobble-rush wobble
sudo git clone https://github.com/maulikhorasiya14/wobble-rush.git /opt/wobble-rush
cd /opt/wobble-rush
sudo python3 -m venv .venv && sudo .venv/bin/pip install -r requirements.txt
sudo mkdir -p data && sudo chown -R wobble data

sudo cp deploy/wobble-rush.env.example /etc/wobble-rush.env     # then edit it
sudo cp deploy/wobble@.service /etc/systemd/system/
sudo systemctl enable --now wobble@8001 wobble@8002

sudo cp deploy/nginx.conf /etc/nginx/sites-available/wobble-rush  # set your domain
sudo ln -s /etc/nginx/sites-available/wobble-rush /etc/nginx/sites-enabled/
sudo certbot --nginx -d play.example.com
sudo nginx -t && sudo systemctl reload nginx
```

Adding a process: start `wobble@8003` and add `server 127.0.0.1:8003;` to
**both** upstreams in the nginx config.

### Settings (`/etc/wobble-rush.env`)

| Variable | Meaning |
|---|---|
| `WOBBLE_BEHIND_PROXY=1` | Trust nginx's `X-Forwarded-*` headers (HTTPS cookies, player addresses). Required behind nginx. |
| `WOBBLE_REDIS_URL` | Redis for room codes and Quick Play across processes. Leave unset for a single process. |
| `WOBBLE_DATABASE` | Where the SQLite database lives. |
| `WOBBLE_THREADS` | Threads per process (one per connected player, plus page loads). Default 400. |
| `WOBBLE_ALLOW_EMBED` | `1` (default) lets game portals show the game in an iframe. |
| `WOBBLE_ADMIN_TOKEN` | Password for the analytics dashboard at `/admin/stats`. Unset = dashboard off. |

## Docker

```bash
docker compose up -d --build      # Redis + two game processes + nginx on :8080
```

Put a TLS-terminating proxy (or the full `deploy/nginx.conf`) in front for HTTPS.

## Updating

```bash
cd /opt/wobble-rush && sudo git pull && sudo .venv/bin/pip install -r requirements.txt
sudo systemctl restart wobble@8001; sleep 20; sudo systemctl restart wobble@8002
```

Restart processes one at a time. Rooms on a restarting process end; players
keep their progress and can find a new show straight away.

## Backups

The database is one file. A safe copy while the game runs:

```bash
sqlite3 /opt/wobble-rush/data/wobble.db ".backup /backups/wobble-$(date +%F).db"
```

## Checklist before launch

- [ ] HTTPS works and `http://` redirects to `https://`.
- [ ] Two browsers on different networks can play the same room (WSS through nginx).
- [ ] Quick Play from two different devices ends up in the same show.
- [ ] `WOBBLE_ADMIN_TOKEN` set; `/admin/stats` shows today's players.
- [ ] Database backups scheduled.
