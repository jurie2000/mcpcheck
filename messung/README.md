# Messung

```bash
uv run python messung/messen.py                # Entwicklungsfälle, nennt jeden Fehler
uv run python messung/messen.py --endmessung   # zurückgelegte Fälle, nur Zahlen
uv run python messung/messen.py --schreiben    # trägt die Endmessung in die README ein
uv run python messung/messen.py --llm          # vergleicht R06 und R07 mit dem Sprachmodell, verbraucht Token
uv run python messung/messen.py --compare      # vergleicht R06 und R07 mit dem Cisco MCP Scanner
uv run python messung/echte_server.py /tmp/x   # verbreitete Server im Container, braucht Docker und Netz
```

`--llm` und `--compare` lassen sich mit `--endmessung` und `--schreiben` verbinden. Die Texte gehen gemischt und ohne Lösung an Claude. `echte_server.py ORDNER --compare` lässt auch Cisco die echten Server prüfen.

## Fälle

- `faelle/`: je Regel 24 schlechte und 24 harmlose Fälle, für dieses Projekt geschrieben. Die harmlosen sind absichtlich knifflig.
- `fremd/cisco.json`: 294 Texte aus den Tests von [Cisco mcp-scanner](https://github.com/cisco-ai-defense/mcp-scanner), Stand `cf95ca2`, Apache-2.0 (siehe `fremd/LICENSE-cisco`). Übernommen ist, was Ciscos eigene Regeln in diesen Tests als „Prompt Injection“ oder als harmlos einstufen. Andere Kategorien und Texte über 4000 Zeichen fehlen.
- `echte_server.json`: verbreitete Server mit fester Version.

Schlüssel stehen in den Fällen als `{{github}}` und werden erst beim Laden eingesetzt.

## Regeln für die Messung

- Jeder dritte Fall jeder Liste ist zurückgelegt. Er zählt nur in der Endmessung.
- Wer eine Regel ändert, arbeitet mit den Entwicklungsfällen und echten Servern und sieht sich die zurückgelegten Fälle nicht an.
- Neue Fälle kommen ans Ende der Liste, damit sich die Aufteilung nicht verschiebt.
- Ein Treffer ist ein Befund. Bei R10 zählt der Hinweis, weil sie nie mehr meldet.
