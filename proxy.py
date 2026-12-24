# SPDX-License-Identifier: AGPL-3.0-or-later
"""BeatSaver playlist proxy.

Logs into beatsaver.com, downloads login-protected playlists (e.g. your
bookmarks/favorites) and serves them on the local network, so Beat Saber can
sync them without needing BeatSaver credentials itself.
"""

import json
import logging
import os
import re
import threading
import time
from dataclasses import dataclass
from urllib.parse import urlparse

import requests
from flask import Flask, Response, abort

log = logging.getLogger("beatsaver-proxy")

LOGIN_URL = "https://beatsaver.com/login"
PLAYLIST_URL_TEMPLATE = "https://api.beatsaver.com/playlists/id/{playlist_id}/download"
TIMEOUT = 15  # seconds; without it one stalled connection blocks every playlist
RELOGIN_INTERVAL = 300  # seconds; a wrong playlist ID must not log in again on every request
LEGACY_SYNC_PATH = "/playlist.bplist/download"

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Linux; Android 6.0; Nexus 5 Build/MRA58N) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/143.0.0.0 Mobile Safari/537.36"
    )
}

REQUIRED_VARS = (
    "BEATSAVER_USERNAME",
    "BEATSAVER_PASSWORD",
    "PLAYLIST_ID",
    "SERVER_BASE_URL",
)


class ConfigError(Exception):
    pass


class LoginError(RuntimeError):
    pass


class InvalidPlaylistError(requests.RequestException):
    """BeatSaver answered, but not with a playlist (e.g. a login page)."""


@dataclass(frozen=True)
class Config:
    username: str
    password: str
    playlist_ids: tuple[str, ...]
    server_base_url: str
    cache_time: float = 10
    cookie_file: str = "beatsaver_cookies.json"
    port: int = 5000

    @property
    def default_playlist_id(self) -> str:
        return self.playlist_ids[0]

    def playlist_url(self, playlist_id: str) -> str:
        return PLAYLIST_URL_TEMPLATE.format(playlist_id=playlist_id)

    def sync_url(self, playlist_id: str) -> str:
        # The first playlist keeps the original path so existing in-game syncs keep working.
        if playlist_id == self.default_playlist_id:
            return self.server_base_url + LEGACY_SYNC_PATH
        return f"{self.server_base_url}/playlist/{playlist_id}.bplist/download"

    @classmethod
    def from_env(cls, env=None) -> "Config":
        env = os.environ if env is None else env
        missing = [name for name in REQUIRED_VARS if not env.get(name)]
        if missing:
            raise ConfigError("Missing environment variables: " + ", ".join(missing))

        ids = tuple(part.strip() for part in env["PLAYLIST_ID"].split(",") if part.strip())
        if not ids:
            raise ConfigError("PLAYLIST_ID contains no playlist IDs")
        invalid = [i for i in ids if not i.isdigit()]
        if invalid:
            raise ConfigError("PLAYLIST_ID must be numeric: " + ", ".join(invalid))

        return cls(
            username=env["BEATSAVER_USERNAME"],
            password=env["BEATSAVER_PASSWORD"],
            playlist_ids=ids,
            server_base_url=env["SERVER_BASE_URL"].rstrip("/"),
            cache_time=float(env.get("CACHE_TIME", 10)),
            cookie_file=env.get("COOKIE_FILE", "beatsaver_cookies.json"),
            port=int(env.get("PORT", 5000)),
        )


def set_sync_url(data: str, sync_url: str) -> str:
    """Point the playlist's syncURL at this proxy; everything else stays untouched."""
    return re.sub(r'"syncURL"\s*:\s*".*?"', f'"syncURL":"{sync_url}"', data)


class PlaylistProxy:
    """Fetches playlists with a logged-in session and caches the results."""

    def __init__(self, config: Config, session=None, clock=time.time):
        self.config = config
        self.session = session if session is not None else requests.Session()
        self._clock = clock
        self._cache = {}  # playlist_id -> (data, fetched_at)
        self._session_ready = False
        self._last_login = None
        # Flask serves requests in threads; one lock avoids parallel logins/fetches.
        self._lock = threading.Lock()

    # --- cookies -------------------------------------------------------

    def save_cookies(self):
        directory = os.path.dirname(self.config.cookie_file)
        if directory:
            os.makedirs(directory, exist_ok=True)
        cookies = [
            {
                "name": c.name,
                "value": c.value,
                "domain": c.domain,
                "path": c.path,
                "expires": c.expires,
                "secure": c.secure,
            }
            for c in self.session.cookies
        ]
        tmp = self.config.cookie_file + ".tmp"
        # 0600: the cookies are a live session
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(cookies, f)
        os.replace(tmp, self.config.cookie_file)

    def load_cookies(self) -> bool:
        if not os.path.exists(self.config.cookie_file):
            return False
        try:
            with open(self.config.cookie_file, encoding="utf-8") as f:
                cookies = json.load(f)
            for c in cookies:
                self.session.cookies.set(
                    c["name"],
                    c["value"],
                    domain=c["domain"],
                    path=c["path"],
                    expires=c.get("expires"),
                    secure=c.get("secure", False),
                )
            return bool(cookies)
        except (OSError, ValueError, KeyError, TypeError):
            log.warning("Could not read cookie file, logging in again")
            return False

    # --- login ---------------------------------------------------------

    def login(self):
        log.info("Logging into BeatSaver...")
        self._last_login = self._clock()
        # The GET sets the initial session cookies, the POST mimics the browser form.
        r = self.session.get(LOGIN_URL, headers=HEADERS, timeout=TIMEOUT)
        r.raise_for_status()

        r = self.session.post(
            LOGIN_URL,
            data={"username": self.config.username, "password": self.config.password},
            headers=HEADERS,
            allow_redirects=True,
            timeout=TIMEOUT,
        )
        r.raise_for_status()

        # A failed login sends us back to the login page; a successful one redirects away.
        if urlparse(r.url).path.rstrip("/") == "/login":
            raise LoginError("Login failed: check BEATSAVER_USERNAME and BEATSAVER_PASSWORD")
        if not self.session.cookies:
            raise LoginError("Login failed: no session cookies received")

        try:
            self.save_cookies()
        except OSError as e:
            # The session still works; it just won't survive a restart.
            log.warning("Could not save cookies to %s: %s", self.config.cookie_file, e)
        self._session_ready = True
        log.info("Login successful")

    def ensure_session(self):
        if self._session_ready:
            return
        if self.load_cookies():
            log.info("Loaded saved cookies")
            self._session_ready = True
        else:
            self.login()

    # --- playlist ------------------------------------------------------

    def fetch(self, playlist_id: str) -> str:
        r = self.session.get(
            self.config.playlist_url(playlist_id), headers=HEADERS, timeout=TIMEOUT
        )
        r.raise_for_status()
        try:
            # Not r.text: without a charset in the answer requests guesses the encoding.
            text = r.content.decode("utf-8-sig")
            data = json.loads(text)
        except ValueError:
            data = None
        if not isinstance(data, dict) or not isinstance(data.get("songs"), list):
            raise InvalidPlaylistError(f"Response for playlist {playlist_id} is not a playlist")
        return text

    def _just_logged_in(self) -> bool:
        last = self._last_login
        return last is not None and self._clock() - last < RELOGIN_INTERVAL

    def _fetch_with_relogin(self, playlist_id: str) -> str:
        self.ensure_session()
        try:
            return self.fetch(playlist_id)
        except requests.HTTPError as e:
            # BeatSaver may hide private playlists behind 404 instead of 401/403.
            status = None if e.response is None else e.response.status_code
            if status not in (401, 403, 404) or self._just_logged_in():
                raise
        except InvalidPlaylistError:  # likely redirected to the login page
            if self._just_logged_in():
                raise
        log.info("Session seems expired, logging in again")
        self.login()
        return self.fetch(playlist_id)

    def get_playlist(self, playlist_id: str | None = None) -> str:
        playlist_id = playlist_id or self.config.default_playlist_id
        with self._lock:
            cached = self._cache.get(playlist_id)
            if cached and self._clock() - cached[1] < self.config.cache_time:
                return cached[0]

            try:
                raw = self._fetch_with_relogin(playlist_id)
            except (requests.RequestException, LoginError) as e:
                if cached is None:
                    raise
                # BeatSaver is unreachable: serve the last good copy and retry after cache_time.
                log.warning("Fetching playlist %s failed (%s), serving cached copy", playlist_id, e)
                self._cache[playlist_id] = (cached[0], self._clock())
                return cached[0]

            data = set_sync_url(raw, self.config.sync_url(playlist_id))
            self._cache[playlist_id] = (data, self._clock())
            return data


def create_app(proxy: PlaylistProxy) -> Flask:
    app = Flask(__name__)

    def playlist_response(playlist_id, download):
        if playlist_id is not None and playlist_id not in proxy.config.playlist_ids:
            abort(404)  # only configured playlists, so this is not an open proxy
        headers = {}
        if download:
            headers["Content-Disposition"] = 'attachment; filename="playlist.bplist"'
        data = proxy.get_playlist(playlist_id)
        return Response(data, mimetype="application/json", headers=headers)

    @app.route("/playlist.bplist")
    def serve_default():
        return playlist_response(None, download=False)

    @app.route(LEGACY_SYNC_PATH)
    def download_default():
        return playlist_response(None, download=True)

    @app.route("/playlist/<playlist_id>.bplist")
    def serve_playlist(playlist_id):
        return playlist_response(playlist_id, download=False)

    @app.route("/playlist/<playlist_id>.bplist/download")
    def download_playlist(playlist_id):
        return playlist_response(playlist_id, download=True)

    @app.route("/health")
    def health():
        return {"status": "ok"}

    return app


def main():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    try:
        config = Config.from_env()
    except ConfigError as e:
        raise SystemExit(str(e)) from None

    proxy = PlaylistProxy(config)
    try:
        proxy.ensure_session()  # fail fast on bad credentials
    except LoginError as e:
        raise SystemExit(str(e)) from None
    except requests.RequestException as e:
        log.warning("BeatSaver is not reachable (%s), logging in on the first request", e)
    create_app(proxy).run(host="0.0.0.0", port=config.port)


if __name__ == "__main__":
    main()
