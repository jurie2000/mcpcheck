# Etappe 0 (Machbarkeit): Umsetzungsplan

> **For agentic workers:** REQUIRED SUB-SKILL: superpowers:executing-plans. Steps use checkbox (`- [ ]`) syntax.

**Goal:** MCP-Server aus Claude Code und Claude Desktop finden und die Werkzeugliste eines lokalen Servers als JSON abrufen, ohne dass sein Code den Rechner erreicht.

**Architecture:** Finder lesen Konfigurationsdateien und liefern `ServerConfig`. `launcher` übersetzt `uvx`/`npx`-Aufrufe in ein Paket. `container` installiert das Paket in ein Docker-Volume (mit Netz) und startet es danach ohne Netz. `fetch` spricht über stdio mit dem Container und liefert einen `ToolSnapshot`.

**Tech Stack:** Python 3.12, mcp 2.x, Pydantic, Typer, pytest, Docker

**Spec:** https://claude.ai/artifact/8jWpJHYYWVw7gJqGDjjgf9

## Global Constraints

- Python >= 3.12, `mcp>=2.4,<3`
- Kein Werkzeug wird je aufgerufen, nur `tools/list`.
- Fremde Server laufen nur im Container: keine Dateien des Nutzers, keine echten Schlüssel, Netz nur beim Installieren.
- Werte aus `env`, `headers` und URLs erscheinen in keiner Ausgabe.
- Fehlt die Werkzeugliste, sagt die Ausgabe das; sie meldet nie „nichts gefunden“.

## Review Focus

- Kaputtes JSON in einer von mehreren Dateien: Problem melden, die anderen trotzdem lesen (Task 1).
- Gleicher Servername in zwei Dateien: nicht raten, vollständige Kennung verlangen (Task 4).
- Paketname, der mit `-` beginnt oder auf eine URL zeigt: ablehnen (Task 2).
- Server antwortet nie: nach Zeitlimit abbrechen, Container und Volume entfernen (Task 3).
- Steuerzeichen in Servernamen und Beschreibungen: im Terminal unschädlich ausgeben (Task 4).

### Task 1: Konfiguration finden

**Files:** Create `src/mcpcheck/models.py`, `src/mcpcheck/finders/{__init__,base,claude_code,claude_desktop}.py`; Test `tests/test_finders.py`

**Interfaces:** Produces `ServerConfig(name, client, scope, source, transport, command, args, env, url, headers)` mit `.id == "client:scope:name"`, `Discovery(servers, problems)`, `find_all(home: Path, project: Path) -> Discovery`

- [x] Tests: lokale, projektweite und benutzerweite Server aus Claude Code; Desktop-Datei; kaputtes JSON; ungültiger Eintrag; fehlende Dateien
- [x] Tests schlagen fehl, umsetzen, `uv run pytest tests/test_finders.py` ist grün, Commit

### Task 2: Startbefehl übersetzen

**Files:** Create `src/mcpcheck/launcher.py`; Test `tests/test_launcher.py`

**Interfaces:** Produces `parse_launch(command: str, args: list[str]) -> Launch(ecosystem, package, executable, args)`; wirft `UnsupportedLauncher`

- [x] Tests: `uvx paket@1.0`, `uvx --from paket==1 befehl`, `npx -y @scope/paket@1.0 arg`, unbekannte Optionen, URLs, andere Befehle
- [x] Umsetzen, `uv run pytest tests/test_launcher.py` ist grün, Commit

### Task 3: Container und Abruf

**Files:** Create `src/mcpcheck/container.py`, `src/mcpcheck/fetch.py`; Test `tests/test_container.py`, `tests/test_docker.py`

**Interfaces:** Consumes `ServerConfig`, `Launch`. Produces `Sandbox(server, launch, settings)` als Kontextmanager mit `.run_command() -> list[str]`; `fetch_tools(server, settings) -> ToolSnapshot`

- [x] Tests ohne Docker: `--network none`, keine Bind-Mounts, Platzhalter statt echter `env`-Werte
- [x] Tests mit Docker (`-m docker`): alter Server `mcp-server-time==2026.8.18`, neuer Server `mcp-server-time==2026.12.18`, npm-Server, Zeitlimit, Aufräumen
- [x] Umsetzen, beide Testgruppen sind grün, Commit

### Task 4: Kommandozeile

**Files:** Create `src/mcpcheck/cli.py`, `README.md`; Test `tests/test_cli.py`

**Interfaces:** `mcpcheck list`, `mcpcheck tools NAME [--out DATEI]`

- [x] Tests: keine Geheimnisse in der Ausgabe, doppelter Name, Steuerzeichen, Exit-Code 2 bei Fehlern
- [x] Umsetzen, `uv run pytest` ist grün, Commit
