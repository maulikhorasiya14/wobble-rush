"""gunicorn settings for one Wobble Rush server process.

Each process keeps its rooms in memory and every WebSocket holds a thread, so
a process runs ONE worker with many threads. Run several processes (one per
port, e.g. with deploy/wobble@.service) behind nginx (deploy/nginx.conf), which
sends everyone in a room to the same process, and share Redis between them.
"""
import os

bind = os.environ.get("WOBBLE_BIND", "127.0.0.1:8001")
workers = 1                      # rooms live in this process's memory
worker_class = "gthread"         # flask-sock WebSockets need a thread each
threads = int(os.environ.get("WOBBLE_THREADS", "400"))   # ~1 per connected player, plus HTTP
timeout = 60                     # worker heartbeat (WebSockets themselves can stay open for hours)
graceful_timeout = 20
keepalive = 30
accesslog = "-"
errorlog = "-"
loglevel = os.environ.get("WOBBLE_LOG_LEVEL", "info")
# Don't let a slow request headers flood use up threads.
limit_request_line = 4096
limit_request_fields = 60
