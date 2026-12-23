# mcpcheck

Prüft die MCP-Server auf deinem Rechner auf Sicherheitsprobleme.

**Stand:** Etappe 1. Das Programm prüft die Konfiguration mit fünf Regeln. Die Prüfung der Werkzeuge folgt in Etappe 2.

## Benutzung

Voraussetzungen: [uv](https://docs.astral.sh/uv/) und für `tools` Docker.

```bash
uv run mcpcheck scan                        # prüft die Konfiguration, startet keinen Server
uv run mcpcheck scan --format json          # dasselbe für Programme
uv run mcpcheck list                        # zeigt nur die gefundenen Server
uv run mcpcheck tools NAME --out name.json  # startet einen Server im Container
```

`scan` und `list` prüfen den aktuellen Ordner und dein Benutzerverzeichnis. Um ein anderes Projekt zu prüfen, dort ausführen: `uv run --project /pfad/zu/mcpcheck mcpcheck scan`

Gelesen werden Claude Code (`.mcp.json`, `~/.claude.json`) und Claude Desktop (`claude_desktop_config.json`).

## Regeln

| Regel | Meldet |
| --- | --- |
| R01 | Schlüssel oder Token im Klartext |
| R02 | Paket oder Docker-Image ohne feste Version |
| R03 | Zugriff auf das ganze Benutzerverzeichnis oder die ganze Platte |
| R04 | Entfernter Server ohne Verschlüsselung |
| R05 | Startbefehl lädt Code nach und führt ihn aus |

Der Bericht nennt nur die Fundstelle, nie den Schlüssel selbst. Was eine Regel nicht beurteilen kann, steht als `NICHT GEPRÜFT` im Bericht.

Exit-Code von `scan`: 0 ohne Befund, 1 mit Befund, 2 wenn eine Konfiguration nicht lesbar war.

## So bleibt dein Rechner geschützt

Ein MCP-Server ist fremder Code. `mcpcheck tools` startet ihn deshalb nur in Docker:

- Das Paket wird mit Netz in ein leeres Volume installiert. Dieser Schritt sieht weder deine Dateien noch deine Schlüssel.
- Danach läuft der Server ohne Netz und ohne deine Dateien. Statt der Werte aus `env` bekommt er Platzhalter.
- Startargumente gibt der Scanner unverändert weiter. Der Container hat aber kein Netz, um sie zu verschicken.
- Es wird nie ein Werkzeug aufgerufen.

## Grenzen

- Kein Befund heißt nicht „sicher“, sondern nur, dass diese Regeln nichts gefunden haben.
- Wie zuverlässig die Regeln sind, wird erst in Etappe 3 gemessen.
- `tools` startet nur Server, die mit `uvx`, `npx` oder verwandten Befehlen starten. Entfernte Server folgen später.
- Server, die zum Start einen gültigen Schlüssel oder Netz brauchen, liefern keine Werkzeugliste. Das wird als Fehler gemeldet.

## Entwicklung

```bash
uv run pytest             # schnelle Tests
uv run pytest -m docker   # echte Server, braucht Docker und Netz
```

Hinter einem Proxy ergänzt `MCPCHECK_INSTALL_DOCKER_ARGS` Docker-Optionen für den Installationsschritt.
