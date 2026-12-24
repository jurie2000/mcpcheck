#!/usr/bin/env bash
# Läuft in der GitHub Action. Der geprüfte Ordner kann aus einem fremden Pull Request stammen.
set -euo pipefail

sarif="$RUNNER_TEMP/mcpcheck.sarif"
cd -- "$ORDNER"

# Leeres Benutzerverzeichnis: Nur das Repo zählt, nicht die Einstellungen des Rechners.
code=0
report=$(HOME=$(mktemp -d "$RUNNER_TEMP/home.XXXXXX") "$MCPCHECK" scan --sarif "$sarif" 2>&1) || code=$?

# Texte aus dem Repo dürfen im Protokoll keine Befehle an GitHub auslösen.
stop=$(od -An -N16 -tx1 /dev/urandom | tr -d ' \n')
echo "::stop-commands::$stop"
printf '%s\n' "$report"
echo "::$stop::"

# Eingerückt zeigt GitHub den Bericht als reinen Text an.
{
  printf '## mcpcheck\n\n'
  printf '%s\n' "$report" | sed 's/^/    /'
} >>"$GITHUB_STEP_SUMMARY"

if [ -f "$sarif" ]; then
  echo "sarif=$sarif" >>"$GITHUB_OUTPUT"
fi

case $code in
  0) ;;
  1) echo "::error title=mcpcheck::Die MCP-Konfiguration hat Befunde. Der Bericht steht in der Zusammenfassung." ;;
  *) echo "::error title=mcpcheck::Die Prüfung ist unvollständig. Der Bericht steht in der Zusammenfassung." ;;
esac
exit "$code"
