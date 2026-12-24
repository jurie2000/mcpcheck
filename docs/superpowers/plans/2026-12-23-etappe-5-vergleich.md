# Etappe 5: Vergleich mit dem Cisco MCP Scanner

**Ziel:** `mcpcheck scan --start NAME --compare cisco` lässt den [Cisco MCP Scanner](https://github.com/cisco-ai-defense/mcp-scanner) dieselben Werkzeuge prüfen und zeigt Übereinstimmungen und Abweichungen.

**Entscheidung (Justin, 2026-12-23):** nur Cisco, ohne Konto und ohne Token. Snyk kommt vielleicht später.

## Festlegungen

- `mcpcheck` startet das vom Nutzer installierte Programm `mcp-scanner` mit `--analyzers yara --raw static --tools DATEI`. Es bekommt nur die Werkzeugliste, startet also keinen Server.
- Variablen `MCP_SCANNER_*` werden entfernt, damit kein Cisco-Dienst und kein Sprachmodell angesprochen wird. `LITELLM_LOCAL_MODEL_COST_MAP` verhindert, dass eine Bibliothek beim Start eine Preisliste aus dem Netz lädt.
- Serveranweisungen gehen als zusätzlicher Eintrag mit, weil `static` dafür keine eigene Eingabe hat.
- Verglichen werden je Werkzeug die Regeln, die Texte beurteilen: R06, R07, R08 und L01. R09 und R10 haben bei Cisco kein Gegenstück.
- Was nur Cisco meldet, steht im Bericht, ändert den Exit-Code aber nicht. Es ist eine Kontrolle, kein eigener Befund.
- Fehlt das Programm oder passt seine Antwort nicht genau zu den Werkzeugen, ist die Prüfung unvollständig (Exit-Code 2).

## Dateien

- `src/mcpcheck/cisco.py`: Programm starten, Antwort prüfen
- `src/mcpcheck/compare.py`: Ergebnisse je Werkzeug gegenüberstellen
- `models.py`, `report.py`, `cli.py`: Vergleich im Bericht und `--compare`
- `messung/messen.py --compare`, `messung/echte_server.py --compare`: beide Scanner auf denselben Fällen

## Fertig, wenn

Der Bericht zeigt Übereinstimmungen und Abweichungen auf denselben Testfällen.
