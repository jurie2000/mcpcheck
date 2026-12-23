# Etappe 1 (Konfiguration prüfen): Umsetzungsplan

> **For agentic workers:** REQUIRED SUB-SKILL: superpowers:executing-plans. Steps use checkbox (`- [ ]`) syntax.

**Goal:** `mcpcheck scan` prüft alle gefundenen Server mit R01 bis R05 und erklärt jeden Befund mit Fundstelle, Grund und Lösung.

**Architecture:** Jede Regel ist eine Klasse mit `check(server) -> Iterator[Finding | Skipped]` und kennt weder Dateien noch Ausgabe. `scan` wendet alle Regeln an und liefert einen `Report`. `report` macht daraus Terminaltext; JSON kommt direkt aus dem Modell.

**Tech Stack:** wie Etappe 0

**Spec:** https://claude.ai/artifact/8jWpJHYYWVw7gJqGDjjgf9

## Global Constraints

- Kein Netz, kein Docker, kein Start eines Servers.
- Befunde nennen Feldnamen wie `env.GITHUB_TOKEN`, nie Werte.
- Kann eine Regel etwas nicht beurteilen, liefert sie `Skipped` mit Grund. Schweigen heißt: geprüft und nichts gefunden.
- Der Bericht sagt nie „sicher“ und nennt R06 bis R10 als nicht geprüft.
- Exit-Code: 0 ohne Befund, 1 mit Befund, 2 wenn eine Konfiguration nicht lesbar war.

## Review Focus

- `${VAR:-geheim}`: Der Standardwert steht im Klartext da und zählt (Task 1).
- Harmlose Felder wie `MAX_TOKENS=4096` oder `TOKEN_FILE=/pfad` lösen R01 nicht aus (Task 1).
- `cmd /c npx paket` unter Windows wird wie `npx paket` geprüft (Task 1).
- Pfade hinter dem Image bei `docker run` liegen im Container und lösen R03 nicht aus (Task 1).
- `curl …/health && node server.js` lädt keinen Code nach und löst R05 nicht aus (Task 1).

### Task 1: Regeln

**Files:** Create `src/mcpcheck/{interpolate,docker_args}.py`, `src/mcpcheck/rules/{__init__,base,secrets,versions,access,transport,remote_code}.py`; Modify `src/mcpcheck/{models,launcher}.py`; Test `tests/test_rules.py`, `tests/test_launcher.py`

**Interfaces:** Produces `Finding(rule, kind, title, server_id, source, field, reason, fix)`, `Skipped(rule, server_id, reason)`, `RULES: tuple[Rule, ...]`

- [x] Tabellentests je Regel mit auslösenden und harmlosen Beispielen
- [x] Umsetzen, `uv run pytest` ist grün

### Task 2: Lauf und Bericht

**Files:** Create `src/mcpcheck/{scan,report}.py`; Modify `src/mcpcheck/cli.py`, `README.md`; Test `tests/test_scan.py`, `tests/beispiele/{unsicher,sauber}/.mcp.json`

**Interfaces:** Consumes `RULES`, `Discovery`. Produces `scan(found: Discovery) -> Report`, `mcpcheck scan [--format text|json]`

- [x] Tests: unsicheres Beispiel löst genau R01 bis R05 aus, sauberes keine; keine Werte in der Ausgabe; Exit-Codes; JSON ist gültig
- [x] Umsetzen, `uv run pytest` ist grün, Commit
