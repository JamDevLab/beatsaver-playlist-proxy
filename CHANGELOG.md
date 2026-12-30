# Changelog

**English** · [Deutsch](CHANGELOG.de.md)

All notable changes are documented here. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), versions follow [Semantic Versioning](https://semver.org/).

## [Unreleased]

## [0.1.1] - 2026-12-30

### Changed

- The quick start keeps the login in a `.env` file instead of the compose file; the repository's `docker-compose.yml` uses the published image.
- The cookie file is written in one step and readable only by its owner.
- A release is only published when the tests pass.

### Fixed

- Requests to BeatSaver have a time limit. A stalled connection no longer blocks all playlists.
- A deleted or mistyped playlist ID no longer logs in again on every request, only once every 5 minutes.
- The container starts even when BeatSaver is unreachable, and logs in on the first request.
- Umlauts and other special characters in playlist and song names always arrive intact.
- An answer without a song list is no longer passed on as a playlist; the last good copy is served instead.

## [0.1.0] - 2026-12-12

### Added

- Logs into BeatSaver and serves login-protected playlists so Beat Saber can sync them.
- Rewrites only the playlist's `syncURL` to point at the proxy.
- Several playlists via comma-separated `PLAYLIST_ID` (`/playlist/<id>.bplist`); the first one is also served at `/playlist.bplist`.
- Cache with automatic re-login when the session expires (401, 403, 404 or a login page instead of a playlist), and fallback to the last good copy when BeatSaver is unreachable. Invalid answers are never cached.
- Login cookies are persisted as JSON in `/data`.
- Docker image for amd64 and arm64 with healthcheck and a `/health` endpoint.

[Unreleased]: https://github.com/JamDevLab/beatsaver-playlist-proxy/compare/v0.1.1...HEAD
[0.1.1]: https://github.com/JamDevLab/beatsaver-playlist-proxy/compare/v0.1.0...v0.1.1
[0.1.0]: https://github.com/JamDevLab/beatsaver-playlist-proxy/releases/tag/v0.1.0
