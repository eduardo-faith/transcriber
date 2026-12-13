# Transcriber

## Versionierung

`VERSION` (Projekt-Root) ist die einzige Versionsquelle — `app/__init__.py` liest sie
zur Laufzeit ein (`/health`, Footer der Web-UI). Sie wird außerdem von Release-Argus
per GitHub-Contents-API gepollt, um neue Versionen zu erkennen und darüber das
Update-Webhook (`POST /api/system/update`) auszulösen.

**`VERSION` ohne abschließenden Zeilenumbruch schreiben** (nur `0.2.2`, kein `\n` am
Ende) — Argus liest den Dateiinhalt direkt als SemVer-String und scheitert sonst mit
„failed to convert … to a semantic version“. Beim Bump also `printf '%s' "$VERSION" > VERSION`
statt `echo` benutzen, oder im Editor die automatische Endzeile für diese Datei abschalten.

**Vor jedem Commit, der im Container sichtbares Verhalten ändert** (Feature, Fix,
UI-Änderung, API-Änderung, Doku-relevante Änderung) `VERSION` nach SemVer hochzählen:

- **PATCH** (`0.1.0` → `0.1.1`): Bugfix, kleine UI-Anpassung, kein neues Verhalten.
- **MINOR** (`0.1.1` → `0.2.0`): neues Feature, neuer Endpunkt, rückwärtskompatibel.
- **MAJOR** (`0.x.y` → `1.0.0`): Breaking Change (API/Config/DB-Migration nicht
  automatisch kompatibel, Nutzer muss manuell eingreifen).

Rein interne Änderungen ohne Auswirkung auf den laufenden Container (Doku-Tippfehler,
Kommentare, reines Refactoring ohne Verhaltensänderung) brauchen keinen Bump.

Der Bump gehört **in denselben Commit** wie die Änderung, nicht in einen separaten
"bump version"-Commit — sonst sieht Argus eine neue Version, bevor der zugehörige
Code gepusht ist.
