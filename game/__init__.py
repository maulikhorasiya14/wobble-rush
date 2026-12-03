"""Flask application factory."""
from __future__ import annotations

import os

from flask import Flask

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# Everything the page loads comes from this server (three.js and the font are
# bundled). Inline styles are used for small things like progress bars.
CSP = ("default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; "
       "font-src 'self'; connect-src 'self' ws: wss:; worker-src 'self' blob:; manifest-src 'self'; "
       "frame-ancestors *; base-uri 'self'; form-action 'self'")


def create_app(config: dict | None = None) -> Flask:
    app = Flask(__name__)
    # Older versions kept progress in JSON files; they're imported into the database once.
    app.config["SAVE_PATH"] = os.path.join(PROJECT_ROOT, "data", "save.json")
    app.config["DATABASE"] = os.environ.get("WOBBLE_DATABASE", os.path.join(PROJECT_ROOT, "data", "wobble.db"))
    # Several server processes share room codes and Quick Play rooms through Redis.
    app.config["REDIS_URL"] = os.environ.get("WOBBLE_REDIS_URL") or None
    # Make the browser re-check game files on every load so updates show up
    # straight away instead of an old cached copy.
    app.config["SEND_FILE_MAX_AGE_DEFAULT"] = 0
    if config:
        app.config.update(config)

    # Behind nginx (or any proxy): trust its X-Forwarded-For/-Proto/-Host headers,
    # so cookies are marked Secure on HTTPS and players' addresses are right.
    app.config.setdefault("BEHIND_PROXY", os.environ.get("WOBBLE_BEHIND_PROXY") == "1")
    if app.config["BEHIND_PROXY"]:
        from werkzeug.middleware.proxy_fix import ProxyFix
        app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1)
    app.config.setdefault("ALLOW_EMBED", os.environ.get("WOBBLE_ALLOW_EMBED", "1") == "1")

    @app.after_request
    def security_headers(res):
        res.headers.setdefault("X-Content-Type-Options", "nosniff")
        res.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        res.headers.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
        if not app.config["ALLOW_EMBED"]:   # game portals embed the game in an iframe
            res.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
        if res.mimetype == "text/html":
            res.headers.setdefault("Content-Security-Policy", CSP)
        if app.config["BEHIND_PROXY"]:
            from flask import request
            if request.is_secure:
                res.headers.setdefault("Strict-Transport-Security", "max-age=31536000")
        return res

    from . import identity
    from .db import Database
    app.extensions["wobble_db"] = Database(app.config["DATABASE"])
    from .analytics import Analytics
    app.extensions["wobble_analytics"] = Analytics(app.extensions["wobble_db"], clock=app.config.get("CLOCK") or __import__("time").time)
    app.config.setdefault("ADMIN_TOKEN", os.environ.get("WOBBLE_ADMIN_TOKEN"))
    app.after_request(identity.set_cookie)

    from .routes import bp
    app.register_blueprint(bp)

    from .multiplayer import init_multiplayer
    init_multiplayer(app)

    return app
