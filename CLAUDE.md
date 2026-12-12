# BeatSaver Playlist Proxy

Self-hosted Flask proxy that logs into BeatSaver and serves login-protected playlists (typically the user's bookmarks) on the LAN, so Beat Saber's sync button can fetch them.

## Commands

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements-dev.txt
.venv/bin/ruff check . && .venv/bin/pytest -q          # run before reporting anything as done
.venv/bin/pytest -q tests/test_proxy.py::test_health  # single test
docker build -t beatsaver-playlist-proxy .
node tools/make-social.mjs                            # regenerate docs/social-preview.png
```

pytest and ruff settings live in `pyproject.toml`, which is also the version source checked by `release.yml`.

## Structure

- `proxy.py` is the whole app.
  - `Config.from_env()` reads env vars; `PLAYLIST_ID` is a comma-separated list, the first ID is the default playlist.
  - `PlaylistProxy.get_playlist(id)`: per-playlist cache → `ensure_session()` (JSON cookies, else `login()`) → `fetch()` (rejects non-JSON answers) → on 401/403/404 or a non-playlist answer exactly one re-login + retry → `set_sync_url()`. Network/login failures serve the last cached copy; invalid answers are never cached. A lock serializes this (Flask serves in threads).
  - `login()` detects failure by the POST ending up on `/login` again (heuristic, not verified against every BeatSaver response).
  - `set_sync_url()` regex-replaces only `syncURL`; the rest of the playlist stays byte-identical. Maps are downloaded by Beat Saber directly from BeatSaver.
  - `create_app()` serves only configured IDs (404 otherwise).
- Tests inject a fake session and fake clock into `PlaylistProxy` and never hit the network. `tests/fixtures/sample.bplist` is an anonymized real BeatSaver export.
- Releases: tag `vX.Y.Z` → `release.yml` (notes from CHANGELOG via `tools/release-notes.sh`) and `docker.yml` (multi-arch image to `ghcr.io/jamdevlab/beatsaver-playlist-proxy`).

## Must not break

- Routes `/playlist.bplist/download` and port 5000: the user's existing in-game playlist syncs from that URL; the default playlist's `syncURL` must stay on it.
- Env var names and `/data/beatsaver_cookies.json`: existing deployments and their volumes depend on them.
- `.env`, cookie files, `data/` and real `.bplist` exports contain credentials, a live session or personal data; never commit them.

## Decisions

- License: AGPL-3.0-or-later, because this is a self-hosted network service; contributions are inbound = outbound, no CLA (no dual license planned).
- Code of Conduct: kept (CODE_OF_CONDUCT.md), reports go through GitHub's report content or a private security advisory.
