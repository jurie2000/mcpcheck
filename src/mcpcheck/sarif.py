"""Schreibt einen Report als SARIF 2.1.0, das Format für Code Scanning bei GitHub.

Quelle: https://docs.oasis-open.org/sarif/sarif/v2.1.0/sarif-v2.1.0.html
"""

import json
import re
from importlib.metadata import version
from pathlib import Path
from typing import Any
from urllib.parse import quote

from mcpcheck.models import Finding, Report
from mcpcheck.report import printable

Key = tuple[str | int, ...]

_SPACE = re.compile(r"[ \t\r\n]*")
_DECODER = json.JSONDecoder()


def to_sarif(report: Report, project: Path) -> dict[str, Any]:
    root = _root(project.resolve())
    rules: dict[str, dict[str, Any]] = {}
    for finding in report.findings:
        rules.setdefault(
            finding.rule,
            {
                "id": finding.rule,
                "shortDescription": {"text": finding.title},
                "fullDescription": {"text": finding.reason},
                "help": {"text": finding.fix},
            },
        )
    order = list(rules)
    lines: dict[Path, dict[Key, int]] = {}
    for finding in report.findings:
        if finding.source not in lines:
            lines[finding.source] = _read_lines(finding.source)
    not_checked = [f"{s.rule}, {s.server_id}: {s.reason}" for s in report.skipped]
    not_checked += [f"{_uri(p.source, root)}: {p.message}" for p in report.problems]
    return {
        "$schema": "https://json.schemastore.org/sarif-2.1.0.json",
        "version": "2.1.0",
        "runs": [
            {
                "tool": {
                    "driver": {
                        "name": "mcpcheck",
                        "version": version("mcpcheck"),
                        "informationUri": "https://github.com/jurie2000/mcpcheck",
                        "rules": list(rules.values()),
                    }
                },
                "invocations": [
                    {
                        "executionSuccessful": not report.incomplete,
                        "toolExecutionNotifications": [
                            {"level": "warning", "message": {"text": f"Nicht geprüft: {printable(text)}"}}
                            for text in not_checked
                        ],
                    }
                ],
                "results": [
                    {
                        "ruleId": finding.rule,
                        "ruleIndex": order.index(finding.rule),
                        "level": "error" if finding.kind == "befund" else "note",
                        "message": {"text": _message(finding)},
                        "locations": [
                            {
                                "physicalLocation": {
                                    "artifactLocation": {"uri": _uri(finding.source, root)},
                                    "region": {"startLine": _line(finding, lines[finding.source])},
                                }
                            }
                        ],
                    }
                    for finding in report.findings
                ],
            }
        ],
    }


def _message(finding: Finding) -> str:
    detail = f" ({finding.detail})" if finding.detail else ""
    text = f"{finding.title}: {finding.server_id}, Feld {finding.field}{detail}. {finding.reason} {finding.fix}"
    return printable(text)


def _root(project: Path) -> Path:
    """GitHub erwartet Pfade ab dem Hauptordner des Repos, auch wenn ein Unterordner geprüft wird."""
    return next((folder for folder in (project, *project.parents) if (folder / ".git").exists()), project)


def _uri(source: Path, root: Path) -> str:
    source = source.absolute()
    return quote(source.relative_to(root).as_posix()) if source.is_relative_to(root) else source.as_uri()


def _line(finding: Finding, lines: dict[Key, int]) -> int:
    """Die Zeile des Feldes, sonst die des Servers, sonst die erste."""
    server: Key = ("mcpServers", finding.server_id.split(":", 2)[2])
    name, _, rest = finding.field.partition(".")
    field: Key = (name, rest) if rest else (name,)
    if item := re.fullmatch(r"(\w+)\[(\d+)\]", finding.field):
        field = (item[1], int(item[2]))
    return lines.get(server + field) or lines.get(server) or 1


def _read_lines(source: Path) -> dict[Key, int]:
    try:
        return key_lines(source.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        return {}


def key_lines(text: str) -> dict[Key, int]:
    """Ordnet jedem Schlüssel und Listeneintrag eines JSON-Textes seine Zeile zu. Das kann `json` nicht."""
    starts: dict[Key, int] = {}
    try:
        _walk(text, _skip(text, 0), (), starts)
    except (ValueError, IndexError, RecursionError):
        return {}
    lines = {}
    position, line = 0, 1
    for path, start in sorted(starts.items(), key=lambda item: item[1]):
        line += text.count("\n", position, start)
        position = start
        lines[path] = line
    return lines


def _skip(text: str, at: int) -> int:
    match = _SPACE.match(text, at)
    return match.end() if match else at


def _walk(text: str, at: int, path: Key, starts: dict[Key, int]) -> int:
    """Liest einen Wert ab `at` und gibt die Stelle dahinter zurück."""
    starts.setdefault(path, at)
    if text[at] not in "{[":
        return _DECODER.raw_decode(text, at)[1]
    close = "}" if text[at] == "{" else "]"
    at = _skip(text, at + 1)
    index = 0
    while text[at] != close:
        if index:
            if text[at] != ",":
                raise ValueError("Komma fehlt")
            at = _skip(text, at + 1)
        key: str | int = index
        if close == "}":
            start = at
            key, at = _DECODER.raw_decode(text, at)
            if not isinstance(key, str):
                raise ValueError("Schlüssel ist kein Text")
            starts[(*path, key)] = start
            at = _skip(text, at)
            if text[at] != ":":
                raise ValueError("Doppelpunkt fehlt")
            at = _skip(text, at + 1)
        at = _skip(text, _walk(text, at, (*path, key), starts))
        index += 1
    return at + 1
