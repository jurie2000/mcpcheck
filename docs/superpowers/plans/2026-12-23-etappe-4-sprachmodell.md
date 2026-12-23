# Etappe 4: Sprachmodell

**Ziel:** `mcpcheck scan --start NAME --llm` lässt Claude die Werkzeugtexte lesen und findet umschriebene Anweisungen, die R07 übersieht.

**Entscheidung (Justin, 2026-12-23):** Abrechnung über das Claude-Abo, nicht über einen API-Schlüssel.

## Weg

`mcpcheck` startet das unveränderte, vom Nutzer installierte und angemeldete Claude Code mit `claude -p`. Das zählt auf die [Limits des Abos](https://support.claude.com/en/articles/15036540-use-the-claude-agent-sdk-with-your-claude-plan).

- `mcpcheck` bietet keine Anmeldung an und liest oder speichert keine Zugangsdaten. Fremden Programmen ist beides [nicht erlaubt](https://code.claude.com/docs/en/legal-and-compliance).
- Für Produkte und Dienste verlangt Anthropic API-Schlüssel. Wer `mcpcheck` in einen Dienst einbaut, braucht einen anderen Weg.

## Festlegungen

- Vor dem Start werden alle Variablen `ANTHROPIC_*` und `CLAUDE_CODE_USE_*` entfernt, weil `claude -p` einen gesetzten API-Schlüssel sonst dem Abo vorzieht. `claude auth status` muss `claude.ai` oder `oauth_token` nennen.
- `claude -p` führt Hooks und MCP-Server des aktuellen Ordners ohne Rückfrage aus. Deshalb läuft es in einem leeren Ordner, ohne Einstellungen, ohne MCP-Server und ohne Werkzeuge.
- Die Werkzeugtexte sind Daten von Fremden. Sie kommen über die Standardeingabe, als JSON mit sichtbaren Sonderzeichen. Versucht ein Text, das Urteil zu beeinflussen, bleibt der Schaden auf ein falsches Urteil begrenzt.
- Ein Befund braucht ein Zitat, das wörtlich im Text steht. Sonst wird er zum Hinweis.
- Fehlt ein Urteil, steht das Werkzeug als `NICHT GEPRÜFT` im Bericht. Scheitert der Aufruf, ist der Exit-Code 2.
- Vor dem Senden nennt das Programm Empfänger, Zahl der Anfragen und geschätzte Token und fragt nach. `--yes` überspringt die Frage. Danach nennt es die verbrauchten Token.
- Ohne `--llm` bleibt alles offline.

## Dateien

- `src/mcpcheck/claude_code.py`: Anmeldung prüfen, eine Anfrage stellen
- `src/mcpcheck/llm.py`: Texte bündeln, Urteile in Ergebnisse umwandeln (Regel L01)
- `src/mcpcheck/scan.py`, `cli.py`: `--llm`, `--llm-model`, `--yes`
- `messung/messen.py --llm`: vergleicht Regeln, Sprachmodell und beide zusammen

## Fertig, wenn

Die Messung zeigt, wie viel das Modell zusätzlich findet und wie viele Token ein Lauf braucht.
