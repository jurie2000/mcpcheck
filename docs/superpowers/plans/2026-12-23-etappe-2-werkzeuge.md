# Etappe 2 (Werkzeuge prüfen): Umsetzungsplan

> **For agentic workers:** REQUIRED SUB-SKILL: superpowers:executing-plans. Steps use checkbox (`- [ ]`) syntax.

**Goal:** `mcpcheck scan --start NAME` prüft die Werkzeuge eines Servers mit R06 bis R10, `mcpcheck approve NAME` gibt sie frei, und spätere Änderungen werden gemeldet.

**Architecture:** Werkzeugregeln bekommen einen `ToolContext` mit Werkzeugliste, den Werkzeugnamen anderer Server und der gespeicherten Freigabe. `approvals` speichert Fingerabdrücke in einer lokalen Datei. `scan` führt beide Regelarten in einem `Report` zusammen.

**Tech Stack:** wie Etappe 0

**Spec:** https://claude.ai/artifact/8jWpJHYYWVw7gJqGDjjgf9

## Global Constraints

- Ohne `--start` oder `--start-all` startet `scan` keinen Server.
- Die Regeln lesen alle Texte, die das Modell sieht: Serveranweisungen, Namen, Beschreibungen und das ganze Schema.
- Der Fingerabdruck umfasst die ganze Definition samt Schema und Annotationen, nur `_meta` nicht.
- R10 liefert nur Hinweise. Hinweise ändern den Exit-Code nicht.
- Exit-Code 2 auch, wenn ein verlangter Server keine Werkzeugliste liefert.

## Review Focus

- Persische Texte und Emojis enthalten legitime unsichtbare Zeichen und lösen R06 nicht aus (Task 1).
- Allgemeine Namen wie `search` in fremden Beschreibungen lösen R08 nicht aus (Task 1).
- Gleicher Servername in zwei Projekten: getrennte Freigaben (Task 2).
- Kaputte Freigabedatei: melden, nicht wie „nie freigegeben“ behandeln und nicht überschreiben (Task 2).
- Ein Server ohne Freigabe: R09 steht als nicht geprüft im Bericht (Task 2).

### Task 1: Werkzeugregeln R06, R07, R08, R10

**Files:** Create `src/mcpcheck/texts.py`, `src/mcpcheck/rules/{hidden_characters,instructions,shadowing,combination}.py`; Modify `src/mcpcheck/rules/{__init__,base}.py`, `src/mcpcheck/models.py`; Test `tests/test_tool_rules.py`

**Interfaces:** Produces `ToolContext(server, snapshot, others, unknown, approval)`, `ToolRule.check(context) -> Iterator[Finding | Skipped]`, `TOOL_RULES`

- [x] Tabellentests mit auslösenden und harmlosen Beispielen, umsetzen, Tests sind grün

### Task 2: Freigaben und R09

**Files:** Create `src/mcpcheck/approvals.py`, `src/mcpcheck/rules/changes.py`; Test `tests/test_approvals.py`

**Interfaces:** Produces `Approval(tools: dict[str, str], instructions: str)`, `fingerprint(snapshot) -> Approval`, `ApprovalStore(path).get(server)`, `.put(server, approval)`; wirft `ApprovalError`

- [x] Tests: geänderte Beschreibung, geändertes Schema, geänderte Annotation, neues Werkzeug, neue Reihenfolge; umsetzen, Tests sind grün

### Task 3: Kommandozeile und Bericht

**Files:** Modify `src/mcpcheck/{cli,scan,report}.py`, `README.md`; Test `tests/test_scan.py`

- [x] Tests: `--start`, `--start-all`, `approve`, Abbruch bei Nein, Exit-Codes; umsetzen, Tests sind grün
- [x] Lauf mit echten Servern, Fehlalarme prüfen, Commit
