<p align="center">
  <img src="app/static/logo.svg" alt="Transcriber-Logo" width="128" height="128">
</p>

# Transcriber

Selbst gehostete App zur **Gesprächstranskription mit Sprecherzuordnung**.
Audiodatei hochladen → ElevenLabs Speech-to-Text (Scribe v2, Diarisierung) →
Transkript mit zugeordneten Sprechern, abrufbar über **Web-Oberfläche** und **REST-API**.

Gedacht für einen Debian-13-LXC auf Proxmox, Betrieb **nur im LAN** (keine Authentifizierung).

## Installation

### 1. Debian-13-LXC anlegen (Proxmox VE Community Scripts)

Lege dir auf dem Proxmox-Host einen **Debian-13**-LXC an, z. B. mit den
[Proxmox VE Community Scripts](https://community-scripts.github.io/ProxmoxVE/)
(Kategorie *Operating System* → **Debian**; beim Erstellen Debian 13 wählen).
Empfehlung: ≥ 2 vCPU, 2 GB RAM, 8 GB Disk.

### 2. App im Container installieren

In der Konsole/SSH des LXC als `root`:

```bash
bash -c "$(curl -fsSL https://raw.githubusercontent.com/eduardo-faith/transcriber/main/install/transcriber-install.sh)"
```

Das Skript installiert die Abhängigkeiten, fragt den **ElevenLabs-API-Key** ab,
richtet den systemd-Dienst ein und zeigt am Ende die URL `http://<container-ip>:8000`.

## Aktualisieren

Im Container einfach:

```bash
update
```

Das aktualisiert **Debian-Pakete und die App**, installiert Abhängigkeiten neu und
startet den Dienst neu. Vom Host aus: `pct exec <CTID> -- update`.

### Update-Webhook (z. B. Release-Argus)

`update` lässt sich auch per HTTP auslösen – praktisch für einen Release-Monitor
wie [Release-Argus](https://release-argus.io), der bei einer neuen Version in
`VERSION` automatisch ein Update anstößt:

```
POST http://<container-ip>:8000/api/system/update
Header: X-Hub-Signature-256: sha256=<HMAC-SHA256(body, UPDATE_WEBHOOK_SECRET)>
```

Das Secret steht in `/etc/transcriber.env` (`UPDATE_WEBHOOK_SECRET`, bei der
Installation automatisch erzeugt und einmalig ausgegeben). Passt zu Argus'
„GitHub-Style“-Webhook (`type: github`, `secret: <Secret>`), z. B.:

```yaml
webhook:
  transcriber_update:
    type: github
    url: http://<container-ip>:8000/api/system/update
    secret: '<UPDATE_WEBHOOK_SECRET>'
    desired_status_code: 202
```

Läuft im Hintergrund (eigene Session, übersteht den Dienst-Neustart), Log unter
`/var/log/transcriber-update.log`. `flock` verhindert überlappende Läufe.

## Nutzung

- **Web:** `http://<container-ip>:8000` – Datei hochladen, optional Sprache und Sprecheranzahl wählen (leer = automatisch), Ergebnis mit farblich getrennten Sprechern ansehen, Sprecher umbenennen, Downloads als TXT/JSON/SRT/VTT.
- **API-Doku (Swagger):** `http://<container-ip>:8000/docs`

### REST-API

| Methode | Pfad | Zweck |
|---|---|---|
| `POST` | `/api/transcriptions` | Multipart-Upload (`file`, optional `language`, `num_speakers`, `episode_number`, `episode_title`, `project`) → `{id, status}` |
| `GET` | `/api/transcriptions` | Jobs auflisten, optional `?status=done`, `?has_episode=true`, `?episode_number=38`, `?project=bromance-daddys` |
| `GET` | `/api/transcriptions/{id}` | Status + Metadaten |
| `GET` | `/api/transcriptions/{id}/result?format=json\|txt\|srt\|vtt\|raw&download=1` | Ergebnis |
| `POST` | `/api/transcriptions/{id}/speakers` | Sprecher umbenennen (JSON `{ "speaker_0": "Anna" }`) |
| `PATCH` | `/api/transcriptions/{id}` | Folgen-Nummer/-Titel nachtragen (JSON `{ "episode_number": 38, "episode_title": "..." }`) |
| `DELETE` | `/api/transcriptions/{id}` | Job + Dateien löschen |
| `GET` | `/health` | Health-Check |

Beispiel:

```bash
curl -F "file=@gespraech.mp3" -F "language=deu" -F "num_speakers=2" \
  http://<container-ip>:8000/api/transcriptions
```

Optional lässt sich pro Job eine Folgen-Nummer, ein Folgen-Titel und ein
**Projekt**-Tag mitgeben — landen unverändert in `metadata.episode_number`,
`metadata.episode_title` bzw. `metadata.project` der `transcript.json`.
`project` ist der wichtigste Filter für Importer: trennt z. B. Bromance-
Daddys-Folgen von jedem anderen, unabhängig in dieser Instanz transkribierten
Material (z. B. `?project=bromance-daddys`, case-sensitive, freie Zeichenkette –
innerhalb eines Projekts konsistent schreiben, am besten als Slug wie
`bromance-daddys`):

```bash
curl -F "file=@folge038.mp3" -F "language=deu" \
  -F "episode_number=38" -F "episode_title=Schaukel-Diplomatie: Unsere Spielplatz-Regeln" \
  -F "project=bromance-daddys" \
  http://<container-ip>:8000/api/transcriptions
```

Nur die für ein Projekt relevanten, fertigen Jobs abrufen (z. B. aus n8n):

```bash
curl "http://<container-ip>:8000/api/transcriptions?project=bromance-daddys&status=done"
```

## Konfiguration

Über `/etc/transcriber.env` (siehe `.env.example`): API-Key, Datenpfad, Modell,
Standardsprache, Audio-Löschung nach Transkription, Upload-Limit, Timeout, Parallelität.
Nach Änderungen: `systemctl restart transcriber`.

## Lokal starten (Entwicklung)

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
export ELEVENLABS_API_KEY=... DATA_DIR=./data
uvicorn app.main:app --reload
```

## Hinweise

- Audios werden nach **erfolgreicher** Transkription gelöscht (`DELETE_AUDIO_AFTER=true`); nur die Transkripte bleiben.
- Logo/Icons liegen in `app/static/` (`logo.svg` ist die Vektor-Quelle); nach einer Logo-Änderung mit `python3 scripts/generate-icons.py` neu erzeugen (braucht `rsvg-convert` + Pillow).
- ElevenLabs rechnet pro Audiostunde ab (auch Stille zählt). Grenzen: bis 10 h / 3 GB pro Datei.
