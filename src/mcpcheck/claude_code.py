"""Stellt Fragen an Claude über das installierte und angemeldete Claude Code.

Die Anmeldung bleibt vollständig bei Claude Code. Zugangsdaten werden hier weder gelesen noch gespeichert.
"""

import json
import os
import shutil
import subprocess
import tempfile
from dataclasses import dataclass
from typing import Any

_LOGIN_TIMEOUT = 30
_ANSWER_TIMEOUT = 300
_SUBSCRIPTION = {"claude.ai", "oauth_token"}


class ClaudeError(RuntimeError):
    """Claude hat nicht oder nicht brauchbar geantwortet."""


@dataclass(frozen=True)
class Answer:
    data: dict[str, Any]
    input_tokens: int
    output_tokens: int
    models: frozenset[str]


class ClaudeCode:
    def __init__(self, model: str) -> None:
        self._model = model

    def check_login(self) -> None:
        """Lässt nur ein Abo zu, damit kein Lauf unbemerkt über einen API-Schlüssel abgerechnet wird."""
        status = _json_object(self._run(["auth", "status"], "", _LOGIN_TIMEOUT))
        if not status.get("loggedIn"):
            raise ClaudeError("Claude Code ist nicht angemeldet, bitte `claude auth login` ausführen")
        if status.get("authMethod") not in _SUBSCRIPTION:
            method = status.get("authMethod")
            raise ClaudeError(f"Claude Code ist nicht mit einem Claude-Abo angemeldet, sondern mit {method}")

    def ask(self, system: str, data: str, schema: dict[str, Any]) -> Answer:
        # Ohne diese Schalter würde Claude Code Hooks, MCP-Server und Einstellungen laden und Werkzeuge haben.
        isolation = ["--tools", "", "--setting-sources", "", "--strict-mcp-config", "--safe-mode"]
        output = ["--output-format", "json", "--json-schema", json.dumps(schema), "--no-session-persistence"]
        args = ["-p", "--model", self._model, "--system-prompt", system, *isolation, *output]
        answer = _json_object(self._run(args, data, _ANSWER_TIMEOUT))
        if answer.get("is_error"):
            raise ClaudeError(f"Claude Code meldet: {str(answer.get('result'))[:300]}")
        result = answer.get("structured_output")
        if not isinstance(result, dict):
            raise ClaudeError("Claude hat kein auswertbares Ergebnis geliefert")
        usage = _dict(answer.get("usage"))
        read = ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens")
        return Answer(
            data=result,
            input_tokens=sum(_number(usage.get(name)) for name in read),
            output_tokens=_number(usage.get("output_tokens")),
            models=frozenset(_dict(answer.get("modelUsage"))),
        )

    def _run(self, args: list[str], text: str, timeout: float) -> str:
        program = shutil.which("claude")
        if program is None:
            raise ClaudeError("Claude Code ist nicht installiert")
        # `claude -p` führt sonst ungefragt aus, was im aktuellen Ordner eingerichtet ist.
        with tempfile.TemporaryDirectory(prefix="mcpcheck-") as empty:
            try:
                done = subprocess.run(
                    [program, *args],
                    input=text,
                    cwd=empty,
                    env=_environment(),
                    capture_output=True,
                    encoding="utf-8",
                    errors="replace",
                    timeout=timeout,
                )
            except subprocess.TimeoutExpired as error:
                raise ClaudeError("Zeitlimit überschritten, Claude Code antwortet nicht") from error
            except OSError as error:
                raise ClaudeError(f"Claude Code startet nicht: {error.strerror}") from error
        if not done.stdout.strip():
            lines = done.stderr.strip().splitlines() or ["keine Ausgabe"]
            raise ClaudeError(f"Claude Code meldet: {lines[-1][:300]}")
        return done.stdout


def _environment() -> dict[str, str]:
    """Ein API-Schlüssel oder anderer Anbieter in der Umgebung hätte bei `claude -p` Vorrang vor dem Abo."""
    blocked = ("ANTHROPIC_", "CLAUDE_CODE_USE_")
    return {name: value for name, value in os.environ.items() if not name.startswith(blocked)}


def _json_object(text: str) -> dict[str, Any]:
    try:
        value = json.loads(text)
    except ValueError:
        value = None
    if not isinstance(value, dict):
        raise ClaudeError("Claude Code antwortet nicht im erwarteten Format, vielleicht ist die Version zu alt")
    return value


def _dict(value: Any) -> dict[str, Any]:
    return value if isinstance(value, dict) else {}


def _number(value: Any) -> int:
    return value if isinstance(value, int) else 0
