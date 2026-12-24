<div align="center">

<img src="docs/icon.svg" width="96" alt="">

# BeatSaver Playlist Proxy

### Sync your private BeatSaver playlists in Beat Saber

**English** · [Deutsch](README.de.md)

[![Release](https://img.shields.io/github/v/release/JamDevLab/beatsaver-playlist-proxy)](https://github.com/JamDevLab/beatsaver-playlist-proxy/releases/latest)
[![License: AGPL-3.0](https://img.shields.io/badge/License-AGPL--3.0-blue)](LICENSE)
[![CI](https://github.com/JamDevLab/beatsaver-playlist-proxy/actions/workflows/ci.yml/badge.svg)](https://github.com/JamDevLab/beatsaver-playlist-proxy/actions/workflows/ci.yml)

</div>

Beat Saber can only sync public playlists, because it cannot log into
BeatSaver. Playlists that need a login, such as your bookmarks, stay out of
reach of the sync button. This small self-hosted proxy logs in for you and
serves those playlists on your local network, so syncing them works like any
public playlist.

Maps are still downloaded directly from BeatSaver; the proxy only handles the
login-protected playlist file.

## Features

- **One-click sync** for your bookmarks and other private playlists
- **Several playlists** from one proxy, each with its own URL
- **Survives outages**: serves the last good copy while BeatSaver is unreachable
- **Stays logged in**: saves the session and logs in again when it expires
- **Small and hardened**: one Python file, Docker image for amd64 and arm64, read-only container

## Privacy

- No ads, no tracking, no analytics.
- Your BeatSaver credentials and session cookies stay on your own server. The
  proxy talks only to beatsaver.com and serves only your local network.

## Quick start

Create a folder with two files. First `.env` with your login and settings;
only you should be able to read it (`chmod 600 .env`):

```ini
BEATSAVER_USERNAME=your-username
BEATSAVER_PASSWORD=your-password
# ID from https://beatsaver.com/playlists/<ID>; several IDs comma-separated
PLAYLIST_ID=123456
# Address under which Beat Saber reaches this proxy (LAN IP of the Docker host)
SERVER_BASE_URL=http://192.168.1.10:5000
```

Then `docker-compose.yml` next to it, and run `docker compose up -d`:

```yaml
services:
  beatsaver-proxy:
    image: ghcr.io/jamdevlab/beatsaver-playlist-proxy:0.1
    container_name: beatsaver-proxy
    env_file: .env                           # login and settings from the file above
    ports:
      - "5000:5000"
    volumes:
      - beatsaver-data:/data                 # keeps login cookies across restarts
    restart: unless-stopped
    # Hardening: unprivileged user, no extra capabilities, read-only filesystem
    user: "1000:1000"
    cap_drop: [ALL]
    security_opt: ["no-new-privileges:true"]
    read_only: true
    tmpfs: [/tmp]

volumes:
  beatsaver-data:
```

Open `http://<LAN-IP>:5000/health` to check that it is running. Then load the
playlist once from `<SERVER_BASE_URL>/playlist.bplist/download` into Beat
Saber. Its `syncURL` points at the proxy, so the sync button fetches updates
through the proxy from then on.

## Installation

From a clone, with Docker (settings in `.env`):

```bash
cp .env.example .env
chmod 600 .env
docker compose up -d --build
```

Without Docker (Python 3.10 or newer):

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
set -a; . ./.env; set +a
.venv/bin/python proxy.py
```

## Configuration

All settings are environment variables.

| Variable             | Required | Default                  | Description                                              |
|----------------------|----------|--------------------------|----------------------------------------------------------|
| `BEATSAVER_USERNAME` | yes      |                          | BeatSaver login name                                     |
| `BEATSAVER_PASSWORD` | yes      |                          | BeatSaver password                                       |
| `PLAYLIST_ID`        | yes      |                          | Playlist ID from `beatsaver.com/playlists/<ID>`; several IDs comma-separated, the first one is served at `/playlist.bplist` |
| `SERVER_BASE_URL`    | yes      |                          | URL under which Beat Saber reaches the proxy, e.g. `http://192.168.1.10:5000` |
| `CACHE_TIME`         | no       | `10`                     | Cache duration in seconds                                |
| `COOKIE_FILE`        | no       | `beatsaver_cookies.json` (`/data/...` in Docker) | Where login cookies are stored   |
| `PORT`               | no       | `5000`                   | Listening port. With Docker, change the right-hand side of `ports` too (`"5000:<PORT>"`) |

| Path                                | Description                                  |
|-------------------------------------|----------------------------------------------|
| `/playlist.bplist`                  | First configured playlist as JSON            |
| `/playlist.bplist/download`         | Same, as a file download                     |
| `/playlist/<id>.bplist`             | Any configured playlist as JSON              |
| `/playlist/<id>.bplist/download`    | Same, as a file download                     |
| `/health`                           | Returns `{"status": "ok"}`                   |

Only playlist IDs listed in `PLAYLIST_ID` are served; other IDs return 404.

## Documentation

### How it works

1. The proxy logs into beatsaver.com (or reuses saved cookies) and downloads
   `https://api.beatsaver.com/playlists/id/<PLAYLIST_ID>/download`.
2. It rewrites the playlist's `syncURL` to point at the proxy. Nothing else in
   the playlist is changed.
3. Each playlist is cached for `CACHE_TIME` seconds. If the session expires
   (HTTP 401, 403 or 404, or a login page instead of a playlist), the proxy
   logs in again once and retries. Invalid answers are never cached.
4. If BeatSaver is unreachable, the proxy keeps serving the last copy it got.

### Security notes

- The proxy has no authentication. Run it on your own network only and don't
  expose it to the internet.
- Keep `.env` (or your compose file) and the data volume private: they hold
  your password and a live session.
- It uses Flask's built-in server, which is fine for a single user in a LAN.

### Known limitations

- The login mimics the BeatSaver web form and may break if BeatSaver changes it.
  A failed login is detected by being redirected back to the login page.

## Development

Requirements: Python 3.10 or newer, Docker for the image.

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements-dev.txt
.venv/bin/ruff check .
.venv/bin/pytest -q
docker build -t beatsaver-playlist-proxy .
```

### Releasing

Set the version in `pyproject.toml`, add the section to `CHANGELOG.md` and
`CHANGELOG.de.md`, then push a tag `vX.Y.Z`. CI creates the GitHub release and
publishes the image to `ghcr.io/jamdevlab/beatsaver-playlist-proxy`.

The social preview is generated with `node tools/make-social.mjs`.

## Contributing

Issues and pull requests are welcome, see [CONTRIBUTING.md](CONTRIBUTING.md). Please report security issues privately as described in [SECURITY.md](SECURITY.md).

## AI assistance

This project was developed with the help of AI tools (Claude by Anthropic). The maintainer set the requirements, made the design decisions and reviewed and tested the results. The code is covered by automated tests (`.venv/bin/pytest -q`) but has not been independently audited. Review it yourself, or have it reviewed, before using it with your BeatSaver credentials. Please report bugs as an issue and security vulnerabilities privately (see [SECURITY.md](SECURITY.md)).

## License

BeatSaver Playlist Proxy is licensed under the [GNU Affero General Public License v3.0](LICENSE) or later (AGPL-3.0-or-later). Copyright (C) 2026 JamDevLab. Third-party components: [THIRD-PARTY-NOTICES.md](THIRD-PARTY-NOTICES.md).

### Disclaimer

Provided without warranty (AGPL-3.0 sections 15 and 16). The proxy logs into your BeatSaver account automatically; you are responsible for using it in line with BeatSaver's terms.

### Trademarks

Beat Saber is a trademark of Beat Games. BeatSaver is a community project. This project is not affiliated with or endorsed by Beat Games or BeatSaver.
