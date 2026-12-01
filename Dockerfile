# One Wobble Rush game process. Run several (and Redis, and nginx in front):
# see docker-compose.yml and DEPLOY.md.
FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY game ./game
COPY wsgi.py gunicorn.conf.py ./
RUN useradd --create-home wobble && mkdir -p /app/data && chown wobble /app/data
USER wobble
ENV WOBBLE_BIND=0.0.0.0:8000 WOBBLE_BEHIND_PROXY=1 WOBBLE_DATABASE=/app/data/wobble.db
EXPOSE 8000
CMD ["gunicorn", "-c", "gunicorn.conf.py", "wsgi:app"]
