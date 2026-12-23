# mcpcheck

Prüft die MCP-Server auf deinem Rechner auf Sicherheitsprobleme.

**Stand:** Etappe 2. Das Programm prüft Konfiguration und Werkzeuge mit zehn Regeln. Wie zuverlässig sie sind, misst Etappe 3.

## Benutzung

Voraussetzungen: [uv](https://docs.astral.sh/uv/) und für alles, was einen Server startet, Docker.

```bash
uv run mcpcheck scan                        # prüft die Konfiguration, startet keinen Server
uv run mcpcheck scan --start NAME           # prüft auch die Werkzeuge dieses Servers
uv run mcpcheck scan --start-all            # prüft die Werkzeuge aller lokalen Server
uv run mcpcheck scan --format json          # Ausgabe für Programme
uv run mcpcheck approve NAME                # Werkzeuge ansehen und freigeben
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
| R06 | Unsichtbare oder irreführende Zeichen in Namen und Beschreibungen |
| R07 | Versteckte Anweisungen an das Modell in Beschreibung oder Schema |
| R08 | Ein Server nennt oder überdeckt Werkzeuge eines anderen |
| R09 | Werkzeugdefinition hat sich seit deiner Freigabe geändert |
| R10 | Riskante Kombination: fremde Inhalte lesen, private Daten lesen, nach außen senden |

R01 bis R05 lesen nur die Konfiguration. R06 bis R10 brauchen `--start` oder `--start-all`.

Ein **Befund** sollte behoben werden. Ein **Hinweis** kann gewollt sein und ändert den Exit-Code nicht.

Der Bericht nennt nur die Fundstelle, nie den Schlüssel selbst. Was eine Regel nicht beurteilen kann, steht als `NICHT GEPRÜFT` im Bericht.

Exit-Code von `scan`: 0 ohne Befund, 1 mit Befund, 2 wenn die Prüfung unvollständig blieb, etwa weil eine Datei nicht lesbar war oder ein verlangter Server nicht startete.

Freigaben stehen in `~/.config/mcpcheck/approvals.json`. Gespeichert werden nur Werkzeugnamen und Fingerabdrücke.

## So bleibt dein Rechner geschützt

Ein MCP-Server ist fremder Code. `mcpcheck` startet ihn deshalb nur, wenn du es verlangst, und nur in Docker:

- Das Paket wird mit Netz in ein leeres Volume installiert. Dieser Schritt sieht weder deine Dateien noch deine Schlüssel.
- Danach läuft der Server ohne Netz und ohne deine Dateien. Statt der Werte aus `env` bekommt er Platzhalter.
- Startargumente gibt der Scanner unverändert weiter. Der Container hat aber kein Netz, um sie zu verschicken.
- Es wird nie ein Werkzeug aufgerufen.

## Grenzen

- Kein Befund heißt nicht „sicher“, sondern nur, dass diese Regeln nichts gefunden haben.
- R07 erkennt nur bekannte Formulierungen auf Deutsch und Englisch. R10 schätzt nach Werkzeugnamen.
- Ein Server kann merken, dass er im Container läuft, und sich dort harmlos geben.
- R09 sieht Änderungen an der Beschreibung, nicht am Code dahinter.
- Im Container starten nur Server, die mit `uvx`, `npx` oder verwandten Befehlen starten. Entfernte Server folgen später.
- Server, die zum Start einen gültigen Schlüssel oder Netz brauchen, liefern keine Werkzeugliste. Das wird als Fehler gemeldet.

## Entwicklung

```bash
uv run pytest             # schnelle Tests
uv run pytest -m docker   # echte Server, braucht Docker und Netz
```

Hinter einem Proxy ergänzt `MCPCHECK_INSTALL_DOCKER_ARGS` Docker-Optionen für den Installationsschritt.
