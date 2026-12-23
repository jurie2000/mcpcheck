# mcpcheck

Prüft die MCP-Server auf deinem Rechner auf Sicherheitsprobleme.

**Stand:** Etappe 0. Das Programm findet Server und liest ihre Werkzeuglisten aus. Prüfregeln folgen in Etappe 1.

## Benutzung

Voraussetzungen: [uv](https://docs.astral.sh/uv/) und für `tools` Docker.

```bash
uv run mcpcheck list                      # findet Server, startet keinen
uv run mcpcheck tools NAME --out name.json  # startet einen Server im Container
```

Gelesen werden Claude Code (`.mcp.json`, `~/.claude.json`) und Claude Desktop (`claude_desktop_config.json`).

## So bleibt dein Rechner geschützt

Ein MCP-Server ist fremder Code. `mcpcheck tools` startet ihn deshalb nur in Docker:

- Das Paket wird mit Netz in ein leeres Volume installiert. Dieser Schritt sieht weder deine Dateien noch deine Schlüssel.
- Danach läuft der Server ohne Netz und ohne deine Dateien. Statt der Werte aus `env` bekommt er Platzhalter.
- Startargumente gibt der Scanner unverändert weiter. Der Container hat aber kein Netz, um sie zu verschicken.
- Es wird nie ein Werkzeug aufgerufen.

## Grenzen

- Nur Server, die mit `uvx` oder `npx` starten. Entfernte Server folgen später.
- Server, die zum Start einen gültigen Schlüssel oder Netz brauchen, liefern keine Werkzeugliste. Das wird als Fehler gemeldet.

## Entwicklung

```bash
uv run pytest             # schnelle Tests
uv run pytest -m docker   # echte Server, braucht Docker und Netz
```

Hinter einem Proxy ergänzt `MCPCHECK_INSTALL_DOCKER_ARGS` Docker-Optionen für den Installationsschritt.
