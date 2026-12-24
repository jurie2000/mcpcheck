"""Lässt den installierten Cisco MCP Scanner dieselbe Werkzeugliste prüfen, nur mit seinen festen Regeln."""

import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Any

from mcpcheck.models import ToolSnapshot

_TIMEOUT = 120
_INSTRUCTIONS = "Serveranweisungen"


class CiscoError(RuntimeError):
    """Der Cisco-Scanner hat nicht oder nicht brauchbar geantwortet."""


class CiscoScanner:
    def scan(self, snapshot: ToolSnapshot) -> dict[str, list[str]]:
        """Nennt je Feld die Namen der gemeldeten Gefahren. Eine leere Liste heißt: nichts gemeldet."""
        fields = [f"tools.{tool.get('name', '')}" for tool in snapshot.tools]
        tools = list(snapshot.tools)
        if snapshot.instructions:
            # Für Serveranweisungen gibt es ohne laufenden Server keine eigene Eingabe.
            fields.insert(0, "instructions")
            tools.insert(0, {"name": _INSTRUCTIONS, "description": snapshot.instructions, "inputSchema": {}})
        threats: dict[str, list[str]] = {field: [] for field in fields}
        for field, names in zip(fields, self.scan_tools(tools), strict=True):
            threats[field] += [name for name in names if name not in threats[field]]
        return threats

    def scan_tools(self, tools: list[dict[str, Any]]) -> list[list[str]]:
        """Nennt die gemeldeten Gefahren in der Reihenfolge der Werkzeuge."""
        answers = self._run(tools)
        if len(answers) != len(tools):
            raise CiscoError(f"Cisco-Scanner hat {len(answers)} statt {len(tools)} Ergebnisse geliefert")
        return [_threats(tool, answer) for tool, answer in zip(tools, answers, strict=True)]

    def _run(self, tools: list[dict[str, Any]]) -> list[Any]:
        program = shutil.which("mcp-scanner")
        if program is None:
            raise CiscoError(
                "Cisco-Scanner fehlt, installieren mit: uv tool install --python 3.13 cisco-ai-mcp-scanner"
            )
        with tempfile.TemporaryDirectory(prefix="mcpcheck-") as folder:
            path = Path(folder) / "tools.json"
            path.write_text(json.dumps({"tools": tools}), encoding="utf-8")
            try:
                done = subprocess.run(
                    [program, "--analyzers", "yara", "--raw", "static", "--tools", str(path)],
                    cwd=folder,
                    env=_environment(),
                    stdin=subprocess.DEVNULL,
                    capture_output=True,
                    encoding="utf-8",
                    errors="replace",
                    timeout=_TIMEOUT,
                )
            except subprocess.TimeoutExpired as error:
                raise CiscoError("Zeitlimit überschritten, der Cisco-Scanner antwortet nicht") from error
            except OSError as error:
                raise CiscoError(f"Cisco-Scanner startet nicht: {error.strerror}") from error
        try:
            answers = json.loads(done.stdout)
        except ValueError:
            answers = None
        if done.returncode != 0 or not isinstance(answers, list):
            raise CiscoError(f"Cisco-Scanner liefert kein auswertbares Ergebnis (Exit-Code {done.returncode})")
        return answers


def _environment() -> dict[str, str]:
    """Ohne Schlüssel bleibt der Scanner bei seinen festen Regeln und spricht keinen Dienst an."""
    env = {name: value for name, value in os.environ.items() if not name.startswith("MCP_SCANNER_")}
    # Eine Bibliothek des Scanners lädt sonst bei jedem Start eine Preisliste aus dem Netz.
    return {**env, "LITELLM_LOCAL_MODEL_COST_MAP": "True"}


def _threats(tool: dict[str, Any], answer: Any) -> list[str]:
    if (
        not isinstance(answer, dict)
        or answer.get("tool_name") != tool.get("name")
        or answer.get("status") != "completed"
        or not isinstance(answer.get("is_safe"), bool)
    ):
        raise CiscoError(f"Cisco-Scanner hat {tool.get('name')} nicht beurteilt")
    if answer["is_safe"]:
        return []
    findings = answer.get("findings")
    analyzers = findings.values() if isinstance(findings, dict) else []
    names = [str(name) for a in analyzers if isinstance(a, dict) for name in a.get("threat_names") or []]
    return names or ["ohne Angabe"]
