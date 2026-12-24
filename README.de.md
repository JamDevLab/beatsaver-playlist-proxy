<div align="center">

<img src="docs/icon.svg" width="96" alt="">

# BeatSaver Playlist Proxy

### Private BeatSaver-Playlists in Beat Saber synchronisieren

[English](README.md) · **Deutsch**

[![Release](https://img.shields.io/github/v/release/JamDevLab/beatsaver-playlist-proxy)](https://github.com/JamDevLab/beatsaver-playlist-proxy/releases/latest)
[![License: AGPL-3.0](https://img.shields.io/badge/License-AGPL--3.0-blue)](LICENSE)
[![CI](https://github.com/JamDevLab/beatsaver-playlist-proxy/actions/workflows/ci.yml/badge.svg)](https://github.com/JamDevLab/beatsaver-playlist-proxy/actions/workflows/ci.yml)

</div>

Beat Saber kann nur öffentliche Playlists synchronisieren, weil es sich nicht
bei BeatSaver anmelden kann. Playlists, die eine Anmeldung brauchen, etwa deine
Lesezeichen, bleiben für die Sync-Schaltfläche unerreichbar. Dieser kleine,
selbst gehostete Proxy meldet sich für dich an und stellt diese Playlists in
deinem lokalen Netzwerk bereit. So lassen sie sich wie jede öffentliche
Playlist synchronisieren.

Die Maps lädt Beat Saber weiterhin direkt von BeatSaver herunter; der Proxy
kümmert sich nur um die durch Anmeldung geschützte Playlist-Datei.

## Funktionen

- **Sync mit einem Klick** für deine Lesezeichen und andere private Playlists
- **Mehrere Playlists** über einen Proxy, jede mit eigener URL
- **Übersteht Ausfälle**: liefert die letzte funktionierende Kopie, solange BeatSaver nicht erreichbar ist
- **Bleibt angemeldet**: speichert die Sitzung und meldet sich neu an, wenn sie abläuft
- **Klein und abgesichert**: eine Python-Datei, Docker-Image für amd64 und arm64, schreibgeschützter Container

## Datenschutz

- Keine Werbung, kein Tracking, keine Analyse.
- Deine BeatSaver-Zugangsdaten und Sitzungs-Cookies bleiben auf deinem eigenen
  Server. Der Proxy spricht nur mit beatsaver.com und bedient nur dein lokales
  Netzwerk.

## Schnellstart

Lege einen Ordner mit zwei Dateien an. Zuerst `.env` mit deinem Login und den
Einstellungen; nur du solltest sie lesen dürfen (`chmod 600 .env`):

```ini
BEATSAVER_USERNAME=your-username
BEATSAVER_PASSWORD=your-password
# ID from https://beatsaver.com/playlists/<ID>; several IDs comma-separated
PLAYLIST_ID=123456
# Address under which Beat Saber reaches this proxy (LAN IP of the Docker host)
SERVER_BASE_URL=http://192.168.1.10:5000
```

Dann daneben `docker-compose.yml`, und starte mit `docker compose up -d`:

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

Öffne `http://<LAN-IP>:5000/health`, um zu prüfen, ob der Proxy läuft. Lade
die Playlist dann einmal von `<SERVER_BASE_URL>/playlist.bplist/download` in
Beat Saber. Ihre `syncURL` zeigt auf den Proxy, die Sync-Schaltfläche holt
Aktualisierungen ab dann über den Proxy.

## Installation

Aus einem Klon, mit Docker (Einstellungen in `.env`):

```bash
cp .env.example .env
chmod 600 .env
docker compose up -d --build
```

Ohne Docker (Python 3.10 oder neuer):

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
set -a; . ./.env; set +a
.venv/bin/python proxy.py
```

## Konfiguration

Alle Einstellungen sind Umgebungsvariablen.

| Variable             | Pflicht | Standard                 | Beschreibung                                             |
|----------------------|---------|--------------------------|----------------------------------------------------------|
| `BEATSAVER_USERNAME` | ja      |                          | BeatSaver-Benutzername                                   |
| `BEATSAVER_PASSWORD` | ja      |                          | BeatSaver-Passwort                                       |
| `PLAYLIST_ID`        | ja      |                          | Playlist-ID aus `beatsaver.com/playlists/<ID>`; mehrere IDs durch Komma getrennt, die erste wird unter `/playlist.bplist` ausgeliefert |
| `SERVER_BASE_URL`    | ja      |                          | URL, unter der Beat Saber den Proxy erreicht, z. B. `http://192.168.1.10:5000` |
| `CACHE_TIME`         | nein    | `10`                     | Cache-Dauer in Sekunden                                  |
| `COOKIE_FILE`        | nein    | `beatsaver_cookies.json` (`/data/...` in Docker) | Speicherort der Login-Cookies    |
| `PORT`               | nein    | `5000`                   | Port, auf dem der Proxy lauscht. Bei Docker auch die rechte Seite von `ports` anpassen (`"5000:<PORT>"`) |

| Pfad                                | Beschreibung                                 |
|-------------------------------------|----------------------------------------------|
| `/playlist.bplist`                  | Erste konfigurierte Playlist als JSON        |
| `/playlist.bplist/download`         | Dasselbe als Dateidownload                   |
| `/playlist/<id>.bplist`             | Jede konfigurierte Playlist als JSON         |
| `/playlist/<id>.bplist/download`    | Dasselbe als Dateidownload                   |
| `/health`                           | Gibt `{"status": "ok"}` zurück               |

Nur die in `PLAYLIST_ID` aufgeführten Playlist-IDs werden ausgeliefert; andere
IDs ergeben 404.

## Dokumentation

### So funktioniert es

1. Der Proxy meldet sich bei beatsaver.com an (oder nutzt gespeicherte Cookies)
   und lädt `https://api.beatsaver.com/playlists/id/<PLAYLIST_ID>/download`
   herunter.
2. Er schreibt die `syncURL` der Playlist so um, dass sie auf den Proxy zeigt.
   Sonst wird nichts an der Playlist verändert.
3. Jede Playlist wird `CACHE_TIME` Sekunden lang zwischengespeichert. Läuft die
   Sitzung ab (HTTP 401, 403 oder 404, oder eine Login-Seite statt einer
   Playlist), meldet sich der Proxy einmal neu an und versucht es erneut.
   Ungültige Antworten werden nie zwischengespeichert.
4. Ist BeatSaver nicht erreichbar, liefert der Proxy weiter die zuletzt
   erhaltene Kopie aus.

### Sicherheitshinweise

- Der Proxy hat keine Authentifizierung. Betreibe ihn nur im eigenen Netzwerk
  und mache ihn nicht aus dem Internet erreichbar.
- Halte `.env` (oder deine Compose-Datei) und das Datenvolume privat: Sie
  enthalten dein Passwort und eine aktive Sitzung.
- Er nutzt den eingebauten Server von Flask. Für eine einzelne Person im
  lokalen Netzwerk reicht das.

### Bekannte Einschränkungen

- Die Anmeldung ahmt das BeatSaver-Webformular nach und kann brechen, wenn
  BeatSaver es ändert. Eine fehlgeschlagene Anmeldung erkennt der Proxy daran,
  dass er zurück auf die Login-Seite geleitet wird.

## Entwicklung

Voraussetzungen: Python 3.10 oder neuer, Docker für das Image.

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements-dev.txt
.venv/bin/ruff check .
.venv/bin/pytest -q
docker build -t beatsaver-playlist-proxy .
```

### Veröffentlichen

Setze die Version in `pyproject.toml`, ergänze den Abschnitt in `CHANGELOG.md`
und `CHANGELOG.de.md` und pushe dann den Tag `vX.Y.Z`. Die CI erstellt das
GitHub-Release und veröffentlicht das Image unter
`ghcr.io/jamdevlab/beatsaver-playlist-proxy`.

Die Social Preview wird mit `node tools/make-social.mjs` erzeugt.

## Mitwirken

Issues und Pull Requests sind willkommen, siehe [CONTRIBUTING.md](CONTRIBUTING.md). Sicherheitslücken bitte privat melden, wie in [SECURITY.md](SECURITY.md) beschrieben.

## KI-Unterstützung

Dieses Projekt wurde mit Hilfe von KI-Werkzeugen (Claude von Anthropic) entwickelt. Anforderungen, Designentscheidungen sowie Prüfung und Test der Ergebnisse liegen beim Maintainer. Der Code ist durch automatische Tests abgedeckt (`.venv/bin/pytest -q`), aber nicht unabhängig geprüft. Prüfe ihn selbst oder lass ihn prüfen, bevor du ihn mit deinen BeatSaver-Zugangsdaten nutzt. Fehler bitte als Issue, Sicherheitslücken privat melden (siehe [SECURITY.md](SECURITY.md)).

## Lizenz

BeatSaver Playlist Proxy steht unter der [GNU Affero General Public License v3.0](LICENSE) oder später (AGPL-3.0-or-later). Copyright (C) 2026 JamDevLab. Komponenten von Drittanbietern: [THIRD-PARTY-NOTICES.md](THIRD-PARTY-NOTICES.md).

### Haftungsausschluss

Ohne Gewährleistung (AGPL-3.0, Abschnitte 15 und 16). Der Proxy meldet sich automatisch in deinem BeatSaver-Konto an; du bist dafür verantwortlich, ihn im Einklang mit den Nutzungsbedingungen von BeatSaver zu verwenden.

### Marken

Beat Saber ist eine Marke von Beat Games. BeatSaver ist ein Community-Projekt. Dieses Projekt steht in keiner Verbindung zu Beat Games oder BeatSaver und wird von ihnen nicht unterstützt.
