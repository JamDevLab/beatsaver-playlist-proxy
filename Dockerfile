# Pinned by digest (python:3.14-slim); Dependabot updates it.
FROM python:3.15-slim@sha256:0f67aa500f18586fe4e9bb124c4431661e28e5254fddab76027fc8b8fc751b8a

LABEL org.opencontainers.image.source="https://github.com/JamDevLab/beatsaver-playlist-proxy" \
      org.opencontainers.image.licenses="AGPL-3.0-or-later"

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    COOKIE_FILE=/data/beatsaver_cookies.json \
    PORT=5000

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY proxy.py .

# Run as an unprivileged user; /data keeps the login cookies across restarts.
RUN useradd --create-home --uid 1000 app \
    && mkdir /data && chown app:app /data
USER app
VOLUME /data

EXPOSE 5000
HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD python -c "import os, urllib.request; urllib.request.urlopen('http://127.0.0.1:' + os.environ['PORT'] + '/health', timeout=4)"

CMD ["python", "proxy.py"]
