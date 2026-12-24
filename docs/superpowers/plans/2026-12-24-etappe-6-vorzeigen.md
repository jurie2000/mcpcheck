# Etappe 6: Vorzeigen

**Ziel:** Ein Pull Request mit unsicherer MCP-Konfiguration schlägt fehl, und das Repo kann öffentlich werden.

**Entscheidungen**

- `scan --sarif DATEI` schreibt SARIF 2.1.0 zusätzlich zum Bericht. So reicht in der Action ein einziger Lauf mit einem Exit-Code.
- Pfade in SARIF sind relativ zum Git-Projekt, Zeilen zeigen auf das betroffene Feld. Geheime Werte stehen nie darin.
- `NICHT GEPRÜFT` wird in SARIF eine Meldung des Laufs (`toolExecutionNotifications`), kein Befund.
- Die Action führt nur Stufe 1 aus: kein Server startet, kein Token, keine Schreibrechte.
- Der Pull Request ist nicht vertrauenswürdig: Eingaben gehen über Umgebungsvariablen, der Bericht darf keine Befehle an GitHub auslösen, `HOME` ist leer.
- Abhängigkeiten der Action kommen aus `uv.lock`, fremde Actions sind auf einen Commit festgelegt.
- Das Paket wird gebaut und getestet, aber nicht auf PyPI veröffentlicht.

**Aufgaben**

1. `src/mcpcheck/sarif.py` und `--sarif`, Tests in `tests/test_sarif.py`, Prüfung gegen das offizielle Schema.
2. `action.yml` und `aktion/pruefen.sh`, Tests in `tests/test_action.py`.
3. `.github/workflows/pruefen.yml`: Tests des Projekts und die Action mit sauberem und unsicherem Beispiel.
4. Paketangaben, Lizenz, Installation aus dem gebauten Paket.
5. README mit Beispielbericht.
6. Nachweis: ein Probe-Pull-Request mit unsicherer `.mcp.json` wird rot.
