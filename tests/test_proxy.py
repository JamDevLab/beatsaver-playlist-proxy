"""Offline tests for proxy.py: no network, fake session and fake clock."""

import json
from pathlib import Path

import pytest
import requests
from requests.cookies import RequestsCookieJar

import proxy
from proxy import (
    Config,
    ConfigError,
    InvalidPlaylistError,
    LoginError,
    PlaylistProxy,
    create_app,
    set_sync_url,
)

BASE = "http://proxy.local:5000"
ENV = {
    "BEATSAVER_USERNAME": "user",
    "BEATSAVER_PASSWORD": "secret",
    "PLAYLIST_ID": "42",
    "SERVER_BASE_URL": BASE,
}
LOGIN_OK_URL = "https://beatsaver.com/"
LOGIN_FAILED_URL = "https://beatsaver.com/login?failed"


def make_response(status, text="", url=""):
    resp = requests.Response()
    resp.status_code = status
    resp.encoding = "utf-8"
    resp.url = url
    resp._content = text.encode()
    return resp


class FakeSession:
    """Stands in for requests.Session; playlist replies are queued.

    A reply is a (status, text) tuple or an exception instance to raise.
    """

    def __init__(self, replies=(), set_cookie_on_login=True):
        self.cookies = RequestsCookieJar()
        self.replies = list(replies)
        self.set_cookie_on_login = set_cookie_on_login
        self.post_url = LOGIN_OK_URL  # final URL after the login redirect
        self.logins = 0
        self.fetched_urls = []

    @property
    def fetches(self):
        return len(self.fetched_urls)

    def get(self, url, **kwargs):
        if url == proxy.LOGIN_URL:
            return make_response(200)
        self.fetched_urls.append(url)
        reply = self.replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        return make_response(reply[0], reply[1])

    def post(self, url, **kwargs):
        self.logins += 1
        if self.set_cookie_on_login:
            self.cookies.set("sid", "abc", domain="beatsaver.com", path="/")
        return make_response(200, url=self.post_url)


class FakeClock:
    def __init__(self, now=1000.0):
        self.now = now

    def __call__(self):
        return self.now


@pytest.fixture
def config(tmp_path):
    return Config(
        username="user",
        password="secret",
        playlist_ids=("42",),
        server_base_url=BASE,
        cache_time=10,
        cookie_file=str(tmp_path / "cookies.json"),
    )


def save_valid_cookies(path):
    cookies = [{"name": "sid", "value": "saved", "domain": "beatsaver.com", "path": "/"}]
    with open(path, "w", encoding="utf-8") as f:
        json.dump(cookies, f)


def make_proxy(config, replies=(), cookies=True, **session_kwargs):
    """Proxy with fake session/clock; by default a saved cookie file skips login."""
    if cookies:
        save_valid_cookies(config.cookie_file)
    session = FakeSession(replies, **session_kwargs)
    clock = FakeClock()
    return PlaylistProxy(config, session=session, clock=clock), session, clock


# --- Config ----------------------------------------------------------------


def test_config_missing_vars_listed():
    with pytest.raises(ConfigError) as exc:
        Config.from_env({"BEATSAVER_USERNAME": "u"})
    msg = str(exc.value)
    for name in ("BEATSAVER_PASSWORD", "PLAYLIST_ID", "SERVER_BASE_URL"):
        assert name in msg
    assert "BEATSAVER_USERNAME" not in msg


def test_config_defaults():
    cfg = Config.from_env(ENV)
    assert cfg.cache_time == 10
    assert cfg.cookie_file == "beatsaver_cookies.json"
    assert cfg.port == 5000


def test_config_overrides():
    cfg = Config.from_env({**ENV, "CACHE_TIME": "2.5", "COOKIE_FILE": "c.json", "PORT": "8080"})
    assert (cfg.cache_time, cfg.cookie_file, cfg.port) == (2.5, "c.json", 8080)


def test_config_strips_trailing_slash():
    cfg = Config.from_env({**ENV, "SERVER_BASE_URL": BASE + "//"})
    assert cfg.server_base_url == BASE


def test_config_playlist_ids_parsed():
    cfg = Config.from_env({**ENV, "PLAYLIST_ID": " 1, 2 ,,3 ,"})
    assert cfg.playlist_ids == ("1", "2", "3")
    assert cfg.default_playlist_id == "1"


@pytest.mark.parametrize("value", [" , ,", "12,abc", "x"])
def test_config_invalid_playlist_ids(value):
    with pytest.raises(ConfigError):
        Config.from_env({**ENV, "PLAYLIST_ID": value})


def test_config_playlist_url():
    cfg = Config.from_env(ENV)
    assert cfg.playlist_url("7") == "https://api.beatsaver.com/playlists/id/7/download"


def test_config_sync_url():
    cfg = Config.from_env({**ENV, "PLAYLIST_ID": "1,2"})
    assert cfg.sync_url("1") == BASE + "/playlist.bplist/download"
    assert cfg.sync_url("2") == BASE + "/playlist/2.bplist/download"


# --- set_sync_url ----------------------------------------------------------


@pytest.mark.parametrize("sep", [":", " : ", ": "])
def test_set_sync_url_overrides(sep):
    out = set_sync_url(f'{{"syncURL"{sep}"https://api.beatsaver.com/old"}}', "http://x/y")
    assert json.loads(out)["syncURL"] == "http://x/y"


def test_set_sync_url_leaves_other_links_unchanged():
    data = '{"image":"https://beatsaver.com/a.png","u":"https://www.beatsaver.com/b"}'
    assert set_sync_url(data, "http://x/y") == data


# --- cookies ---------------------------------------------------------------


def test_cookies_round_trip(config):
    p1, s1, _ = make_proxy(config, cookies=False)
    s1.cookies.set("sid", "abc", domain="beatsaver.com", path="/x")
    p1.save_cookies()

    p2, s2, _ = make_proxy(config, cookies=False)
    assert p2.load_cookies() is True
    (cookie,) = list(s2.cookies)
    assert (cookie.name, cookie.value, cookie.domain, cookie.path) == (
        "sid",
        "abc",
        "beatsaver.com",
        "/x",
    )


def test_load_cookies_missing_file(config):
    p, _, _ = make_proxy(config, cookies=False)
    assert p.load_cookies() is False


def test_load_cookies_corrupt_json(config):
    p, _, _ = make_proxy(config, cookies=False)
    with open(config.cookie_file, "w", encoding="utf-8") as f:
        f.write("{not json")
    assert p.load_cookies() is False


def test_load_cookies_empty_list(config):
    p, _, _ = make_proxy(config, cookies=False)
    with open(config.cookie_file, "w", encoding="utf-8") as f:
        f.write("[]")
    assert p.load_cookies() is False


def test_corrupt_cookie_file_triggers_login(config):
    p, session, _ = make_proxy(config, [(200, '{"t":"ok","songs":[]}')], cookies=False)
    with open(config.cookie_file, "w", encoding="utf-8") as f:
        f.write("garbage")
    assert p.get_playlist() == '{"t":"ok","songs":[]}'
    assert session.logins == 1


# --- login -----------------------------------------------------------------


def test_login_redirect_away_succeeds(config):
    p, session, _ = make_proxy(config, cookies=False)
    p.login()
    assert session.logins == 1
    assert json.load(open(config.cookie_file, encoding="utf-8"))[0]["name"] == "sid"


def test_login_back_on_login_page_fails(config):
    p, session, _ = make_proxy(config, cookies=False)
    session.post_url = LOGIN_FAILED_URL
    with pytest.raises(LoginError):
        p.login()


def test_login_without_cookies_raises(config):
    p, _, _ = make_proxy(config, cookies=False, set_cookie_on_login=False)
    with pytest.raises(LoginError):
        p.login()


def test_login_error_is_runtime_error():
    assert issubclass(LoginError, RuntimeError)


# --- get_playlist ----------------------------------------------------------


def test_cache_hit_within_cache_time(config):
    p, session, clock = make_proxy(
        config, [(200, '{"t":"a","songs":[]}'), (200, '{"t":"b","songs":[]}')]
    )
    assert p.get_playlist() == '{"t":"a","songs":[]}'
    clock.now += 5
    assert p.get_playlist() == '{"t":"a","songs":[]}'
    assert session.fetches == 1


def test_refetch_after_expiry(config):
    p, session, clock = make_proxy(
        config, [(200, '{"t":"a","songs":[]}'), (200, '{"t":"b","songs":[]}')]
    )
    p.get_playlist()
    clock.now += 11
    assert p.get_playlist() == '{"t":"b","songs":[]}'
    assert session.fetches == 2


def test_sync_url_set_on_fetched_data(config):
    body = '{"songs":[],"syncURL":"https://api.beatsaver.com/old"}'
    p, _, _ = make_proxy(config, [(200, body)])
    assert json.loads(p.get_playlist())["syncURL"] == BASE + "/playlist.bplist/download"


def test_missing_cookie_file_triggers_login(config):
    p, session, _ = make_proxy(config, [(200, '{"t":"ok","songs":[]}')], cookies=False)
    p.get_playlist()
    assert session.logins == 1


def test_valid_cookie_file_skips_login(config):
    p, session, _ = make_proxy(config, [(200, '{"t":"ok","songs":[]}')])
    p.get_playlist()
    assert session.logins == 0
    assert session.cookies.get("sid") == "saved"


@pytest.mark.parametrize("status", [401, 403])
def test_auth_error_triggers_one_relogin(config, status):
    p, session, _ = make_proxy(config, [(status, ""), (200, '{"t":"ok","songs":[]}')])
    assert p.get_playlist() == '{"t":"ok","songs":[]}'
    assert session.logins == 1
    assert session.fetches == 2


def test_not_found_triggers_one_relogin(config):
    # BeatSaver may answer 404 for a private playlist when the session is gone.
    p, session, _ = make_proxy(config, [(404, ""), (200, '{"t":"ok","songs":[]}')])
    assert p.get_playlist() == '{"t":"ok","songs":[]}'
    assert session.logins == 1


def test_login_page_instead_of_playlist_triggers_relogin(config):
    p, session, _ = make_proxy(
        config, [(200, "<html>login</html>"), (200, '{"t":"ok","songs":[]}')]
    )
    assert p.get_playlist() == '{"t":"ok","songs":[]}'
    assert session.logins == 1


def test_invalid_response_is_never_cached(config):
    p, session, clock = make_proxy(
        config, [(200, '{"t":"a","songs":[]}'), (200, "<html>"), (200, "<html>")]
    )
    p.get_playlist()
    clock.now += 11
    assert p.get_playlist() == '{"t":"a","songs":[]}'  # stale copy, not the HTML
    assert session.logins == 1


def test_invalid_response_without_cache_raises(config):
    p, _, _ = make_proxy(config, [(200, "<html>"), (200, "<html>")])
    with pytest.raises(InvalidPlaylistError):
        p.get_playlist()


@pytest.mark.parametrize("body", ['{"error":"x"}', '{"songs":null}', "[]"])
def test_answer_without_songs_is_not_a_playlist(config, body):
    p, _, _ = make_proxy(config, [(200, body), (200, body)])
    with pytest.raises(InvalidPlaylistError):
        p.get_playlist()


def test_playlist_is_read_as_utf8_whatever_the_header_says(config):
    p, session, _ = make_proxy(config, [])
    resp = make_response(200, '{"playlistTitle":"Für später","songs":[]}')
    resp.encoding = "latin-1"
    session.get = lambda url, **kwargs: resp
    assert "Für später" in p.get_playlist()


def test_login_survives_unwritable_cookie_file(config, monkeypatch):
    p, session, _ = make_proxy(config, [(200, '{"t":"ok","songs":[]}')], cookies=False)

    def fail():
        raise OSError("read-only")

    monkeypatch.setattr(p, "save_cookies", fail)
    assert p.get_playlist() == '{"t":"ok","songs":[]}'
    assert session.logins == 1


def test_repeated_auth_error_is_not_retried_forever(config):
    p, session, _ = make_proxy(config, [(401, ""), (401, "")])
    with pytest.raises(requests.HTTPError):
        p.get_playlist()
    assert session.logins == 1


def test_wrong_playlist_id_does_not_login_on_every_request(config):
    p, session, clock = make_proxy(config, [(404, "")] * 5)
    for _ in range(2):
        with pytest.raises(requests.HTTPError):
            p.get_playlist()
        clock.now += 60
    assert session.logins == 1
    clock.now += proxy.RELOGIN_INTERVAL
    with pytest.raises(requests.HTTPError):
        p.get_playlist()
    assert session.logins == 2


def test_every_request_has_a_timeout(config, monkeypatch):
    p, session, _ = make_proxy(config, [(200, '{"t":"ok","songs":[]}')], cookies=False)
    seen = []
    for name in ("get", "post"):
        real = getattr(session, name)

        def call(url, real=real, **kwargs):
            seen.append(kwargs.get("timeout"))
            return real(url, **kwargs)

        monkeypatch.setattr(session, name, call)
    p.get_playlist()
    assert seen == [proxy.TIMEOUT] * 3


def test_cookie_file_is_private(config):
    p, _, _ = make_proxy(config, [(200, '{"t":"ok","songs":[]}')], cookies=False)
    p.get_playlist()
    assert Path(config.cookie_file).stat().st_mode & 0o777 == 0o600


def test_server_error_without_cache_reraised_without_login(config):
    p, session, _ = make_proxy(config, [(500, "")])
    with pytest.raises(requests.HTTPError) as exc:
        p.get_playlist()
    assert exc.value.response.status_code == 500
    assert session.logins == 0


# --- stale fallback --------------------------------------------------------


@pytest.mark.parametrize("failure", [requests.ConnectionError("down"), (500, "")])
def test_stale_copy_served_on_fetch_failure(config, failure):
    p, session, clock = make_proxy(config, [(200, '{"t":"a","songs":[]}'), failure])
    assert p.get_playlist() == '{"t":"a","songs":[]}'
    clock.now += 11
    assert p.get_playlist() == '{"t":"a","songs":[]}'
    assert session.fetches == 2
    # The failed attempt reset the timer: no new fetch within cache_time.
    clock.now += 5
    assert p.get_playlist() == '{"t":"a","songs":[]}'
    assert session.fetches == 2


def test_stale_copy_served_when_relogin_fails(config):
    p, session, clock = make_proxy(config, [(200, '{"t":"a","songs":[]}'), (401, "")])
    p.get_playlist()
    session.post_url = LOGIN_FAILED_URL
    clock.now += 11
    assert p.get_playlist() == '{"t":"a","songs":[]}'


def test_connection_error_without_cache_propagates(config):
    p, _, _ = make_proxy(config, [requests.ConnectionError("down")])
    with pytest.raises(requests.ConnectionError):
        p.get_playlist()


# --- multiple playlists ----------------------------------------------------


def test_playlists_cached_independently(config):
    cfg = Config(**{**config.__dict__, "playlist_ids": ("1", "2")})
    replies = [
        (200, '{"t":"one","songs":[]}'),
        (200, '{"t":"two","songs":[]}'),
        (200, '{"t":"one2","songs":[]}'),
    ]
    p, session, clock = make_proxy(cfg, replies)
    assert p.get_playlist("1") == '{"t":"one","songs":[]}'
    assert p.get_playlist("2") == '{"t":"two","songs":[]}'
    assert p.get_playlist("1") == '{"t":"one","songs":[]}'  # cache hit
    assert session.fetched_urls == [cfg.playlist_url("1"), cfg.playlist_url("2")]
    clock.now += 11
    assert p.get_playlist("1") == '{"t":"one2","songs":[]}'
    assert session.fetched_urls[-1] == cfg.playlist_url("1")


def test_default_playlist_used_without_id(config):
    p, session, _ = make_proxy(config, [(200, '{"t":"a","songs":[]}')])
    p.get_playlist()
    assert "/id/42/" in session.fetched_urls[0]


# --- Flask routes ----------------------------------------------------------


@pytest.fixture
def client_and_session(config):
    cfg = Config(**{**config.__dict__, "playlist_ids": ("1", "2")})
    body = '{"songs":[],"syncURL":"https://api.beatsaver.com/old","image":"https://beatsaver.com/i.png"}'
    p, session, _ = make_proxy(cfg, [(200, body)] * 6)
    return create_app(p).test_client(), session


@pytest.fixture
def client(client_and_session):
    return client_and_session[0]


@pytest.mark.parametrize("path", ["/playlist.bplist", "/playlist.bplist/download"])
def test_default_routes_serve_first_id(client_and_session, path):
    client, session = client_and_session
    resp = client.get(path)
    assert resp.status_code == 200
    assert resp.mimetype == "application/json"
    data = resp.get_json()
    assert data["syncURL"] == BASE + "/playlist.bplist/download"
    assert data["image"] == "https://beatsaver.com/i.png"  # unchanged
    assert "/id/1/" in session.fetched_urls[0]


def test_default_download_has_attachment_header(client):
    resp = client.get("/playlist.bplist/download")
    assert resp.headers["Content-Disposition"] == 'attachment; filename="playlist.bplist"'
    assert "Content-Disposition" not in client.get("/playlist.bplist").headers


def test_id_routes_serve_configured_playlist(client_and_session):
    client, session = client_and_session
    resp = client.get("/playlist/2.bplist")
    assert resp.get_json()["syncURL"] == BASE + "/playlist/2.bplist/download"
    assert "/id/2/" in session.fetched_urls[0]
    assert "Content-Disposition" not in resp.headers


def test_id_download_route_has_attachment_header(client):
    resp = client.get("/playlist/2.bplist/download")
    assert resp.status_code == 200
    assert resp.headers["Content-Disposition"] == 'attachment; filename="playlist.bplist"'


@pytest.mark.parametrize("path", ["/playlist/99.bplist", "/playlist/99.bplist/download"])
def test_unconfigured_id_is_404_without_fetch(client_and_session, path):
    client, session = client_and_session
    assert client.get(path).status_code == 404
    assert session.fetches == 0


def test_health(client):
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.get_json() == {"status": "ok"}


def test_set_sync_url_on_real_playlist_format():
    # Anonymized copy of a real BeatSaver bookmarks export.
    path = Path(__file__).parent / "fixtures" / "sample.bplist"
    raw = path.read_text(encoding="utf-8")
    out = json.loads(set_sync_url(raw, "http://proxy.local:5000/playlist.bplist/download"))
    original = json.loads(raw)

    assert out["customData"]["syncURL"] == "http://proxy.local:5000/playlist.bplist/download"
    out["customData"] = original["customData"]
    assert out == original
