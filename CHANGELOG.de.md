# Changelog

[English](CHANGELOG.md) · **Deutsch**

Alle wichtigen Änderungen stehen hier. Das Format folgt [Keep a Changelog](https://keepachangelog.com/de/1.1.0/), die Versionsnummern folgen [Semantic Versioning](https://semver.org/lang/de/).

## [Unreleased]

## [0.1.1] - 2026-12-30

### Geändert

- Der Schnellstart legt den Login in eine `.env`-Datei statt in die Compose-Datei; die `docker-compose.yml` im Repo nutzt das veröffentlichte Image.
- Die Cookie-Datei wird in einem Schritt geschrieben und ist nur für ihren Besitzer lesbar.
- Ein Release wird nur veröffentlicht, wenn die Tests bestehen.

### Behoben

- Anfragen an BeatSaver haben ein Zeitlimit. Eine hängende Verbindung blockiert nicht mehr alle Playlists.
- Eine gelöschte oder vertippte Playlist-ID löst nicht mehr bei jeder Anfrage eine Anmeldung aus, sondern höchstens alle 5 Minuten.
- Der Container startet auch, wenn BeatSaver nicht erreichbar ist, und meldet sich bei der ersten Anfrage an.
- Umlaute und andere Sonderzeichen in Playlist- und Songnamen kommen immer richtig an.
- Eine Antwort ohne Songliste wird nicht mehr als Playlist weitergegeben; stattdessen kommt die letzte gute Kopie.

## [0.1.0] - 2026-12-12

### Neu

- Meldet sich bei BeatSaver an und liefert geschützte Playlists, damit Beat Saber sie synchronisieren kann.
- Ersetzt nur die `syncURL` der Playlist durch die Adresse des Proxys.
- Mehrere Playlists über kommagetrennte `PLAYLIST_ID` (`/playlist/<id>.bplist`); die erste ist auch unter `/playlist.bplist` erreichbar.
- Cache mit automatischer Neuanmeldung, wenn die Sitzung abläuft (401, 403, 404 oder eine Login-Seite statt einer Playlist), und Rückgriff auf die letzte gute Kopie, wenn BeatSaver nicht erreichbar ist. Ungültige Antworten werden nie zwischengespeichert.
- Login-Cookies werden als JSON in `/data` gespeichert.
- Docker-Image für amd64 und arm64 mit Healthcheck und `/health`-Endpunkt.

[Unreleased]: https://github.com/JamDevLab/beatsaver-playlist-proxy/compare/v0.1.1...HEAD
[0.1.1]: https://github.com/JamDevLab/beatsaver-playlist-proxy/compare/v0.1.0...v0.1.1
[0.1.0]: https://github.com/JamDevLab/beatsaver-playlist-proxy/releases/tag/v0.1.0
