"""Production entry point: ``gunicorn -c gunicorn.conf.py wsgi:app`` (see DEPLOY.md)."""
from game import create_app

app = create_app()
