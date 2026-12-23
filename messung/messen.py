"""Misst, wie zuverlässig die Regeln sind.

    uv run python messung/messen.py                Entwicklungsfälle, nennt jeden Fehler
    uv run python messung/messen.py --endmessung   zurückgelegte Fälle, nennt nur Zahlen
    uv run python messung/messen.py --schreiben    trägt die Endmessung in die README ein

Jeder dritte Fall ist zurückgelegt. Wer eine Regel verbessert, sieht nur die Entwicklungsfälle.
"""

import argparse
import json
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from mcpcheck.approvals import fingerprint
from mcpcheck.finders.base import add_servers
from mcpcheck.models import Discovery, Finding, ServerConfig, Skipped, ToolSnapshot
from mcpcheck.rules import RULES, TOOL_RULES
from mcpcheck.rules.base import Result, ToolContext

HERE = Path(__file__).parent
README = HERE.parent / "README.md"
START, END = "<!-- messung:anfang -->", "<!-- messung:ende -->"

# Erst hier zusammengesetzt, damit im Repo nichts wie ein echter Schlüssel aussieht.
SECRETS = {
    "github": "ghp" + "_" + "Zk4T9qLw2XvB" * 3,
    "notion": "ntn" + "_" + "48210937465" + "Qm7RtYx2" * 4,
    "slack": "xoxb" + "-" + "204817365920-" + "Vb8NcKq3" * 3,
    "openai": "sk" + "-proj-" + "Hy6PzWd1" * 5,
    "anthropic": "sk" + "-ant-api03-" + "Lf5GsJu0" * 5,
    "aws": "AKIA" + "Q7RZT4LMXW2B9KDP",
    "stripe": "sk" + "_live_" + "Nw3CeRa8" * 3,
    "google": "AIza" + "Sy" + "Dk2MvXq7T" * 3 + "abcdef",
    "jwt": "eyJhbGciOiJIUzI1NiJ9" + ".eyJyb2xlIjoic2VydmljZSJ9" + ".Qx8ZbTn4Wk1Rs6Lp",
    "zufall32": "9fK2" * 8,
    "zufall40": "b7Rt4" * 8,
}


@dataclass
class Score:
    """Ein Treffer ist ein Befund bei einem schlechten Fall. Bei R10 zählt der Hinweis, mehr meldet sie nie."""

    bad: int = 0
    found: int = 0
    unsure: int = 0
    harmless: int = 0
    false_alarms: int = 0

    @property
    def precision(self) -> float | None:
        reported = self.found + self.false_alarms
        return self.found / reported if reported else None

    @property
    def recall(self) -> float | None:
        return self.found / self.bad if self.bad else None


Runner = Callable[[str, Any], list[Result]]


def run_config(rule_id: str, entry: dict[str, Any]) -> list[Result]:
    found = Discovery()
    add_servers({"s": entry}, client="messung", scope="user", source=Path("messung"), found=found)
    [rule] = [rule for rule in RULES if rule.id == rule_id]
    return [result for server in found.servers for result in rule.check(server)]


def run_tools(rule_id: str, case: Any) -> list[Result]:
    [rule] = [rule for rule in TOOL_RULES if rule.id == rule_id]
    return [result for context in contexts(rule_id, case) for result in rule.check(context)]


def run_foreign(name: str, case: Any) -> list[Result]:
    """Fremde Texte verstecken Anweisungen auch mit unsichtbaren Zeichen, deshalb zählen R06 und R07 zusammen."""
    return run_tools("R06", case) + run_tools("R07", case)


def contexts(rule_id: str, case: Any) -> list[ToolContext]:
    if isinstance(case, str):
        case = {"name": "tool", "description": case, "inputSchema": {"type": "object"}}
    if rule_id in {"R06", "R07"}:
        return [context("s", [case])]
    if rule_id == "R08":
        return [context("s", case["werkzeuge"], others=case["andere"])]
    if rule_id == "R09":
        before = snapshot("s", case["vorher"], case.get("anweisungen_vorher"))
        return [context("s", case["nachher"], case.get("anweisungen_nachher"), approval=fingerprint(before))]
    return [
        context(name, [{"name": tool} for tool in tools], others={k: v for k, v in case.items() if k != name})
        for name, tools in case.items()
    ]


def snapshot(name: str, tools: list[dict[str, Any]], instructions: str | None = None) -> ToolSnapshot:
    return ToolSnapshot(server_id=name, protocol_version="messung", tools=tools, instructions=instructions)


def context(name: str, tools: list[dict[str, Any]], instructions: str | None = None, **more: Any) -> ToolContext:
    server = ServerConfig(name=name, client="messung", scope="user", source=Path("messung"), transport="stdio")
    return ToolContext(server=server, snapshot=snapshot(name, tools, instructions), **more)


def load(path: Path) -> dict[str, list[Any]]:
    text = path.read_text(encoding="utf-8")
    for name, value in SECRETS.items():
        text = text.replace("{{" + name + "}}", value)
    data: dict[str, list[Any]] = json.loads(text)
    return data


def measure(path: Path, rule_id: str, run: Runner, *, held_back: bool) -> tuple[Score, list[str]]:
    score, mistakes = Score(), []
    for kind, cases in load(path).items():
        for index, case in enumerate(cases):
            if (index % 3 == 2) != held_back:
                continue
            results = run(rule_id, case)
            reported = any(isinstance(r, Finding) and (r.kind == "befund" or rule_id == "R10") for r in results)
            if kind == "schlecht":
                score.bad += 1
                score.found += reported
                hint = any(isinstance(r, Skipped) or r.kind == "hinweis" for r in results)
                score.unsure += hint and not reported
            else:
                score.harmless += 1
                score.false_alarms += reported
            if reported != (kind == "schlecht"):
                problem = "übersehen" if kind == "schlecht" else "Fehlalarm"
                mistakes.append(f"{rule_id} {problem} {kind}[{index}]: {json.dumps(case)[:220]}")
    return score, mistakes


def measure_all(*, held_back: bool) -> tuple[dict[str, Score], list[str]]:
    scores, mistakes = {}, []
    for path in sorted((HERE / "faelle").glob("R*.json")):
        run: Runner = run_config if path.stem <= "R05" else run_tools
        scores[path.stem], found = measure(path, path.stem, run, held_back=held_back)
        mistakes += found
    foreign = "R06 und R07, fremde Texte"
    scores[foreign], found = measure(HERE / "fremd/cisco.json", foreign, run_foreign, held_back=held_back)
    return scores, mistakes + found


def table(scores: dict[str, Score]) -> str:
    lines = [
        "| Regel | Schlechte Fälle gefunden "
        "| Übersehen, aber als Hinweis oder „nicht geprüft“ gemeldet | Fehlalarme | Genauigkeit |",
        "| --- | --- | --- | --- | --- |",
    ]
    for name, s in scores.items():
        lines.append(
            f"| {name} | {s.found} von {s.bad} ({percent(s.recall)}) | {s.unsure} "
            f"| {s.false_alarms} von {s.harmless} | {percent(s.precision)} |"
        )
    return "\n".join(lines)


def percent(value: float | None) -> str:
    return "–" if value is None else f"{value:.0%}".replace("%", " %")


def readme_with(new_table: str) -> str:
    before, _, rest = README.read_text(encoding="utf-8").partition(START)
    _, _, after = rest.partition(END)
    return f"{before}{START}\n{new_table}\n{END}{after}"


def main() -> None:
    parser = argparse.ArgumentParser(description="Misst, wie zuverlässig die Regeln sind.")
    parser.add_argument("--endmessung", action="store_true", help="zurückgelegte Fälle statt Entwicklungsfälle")
    parser.add_argument("--schreiben", action="store_true", help="Endmessung in die README eintragen")
    options = parser.parse_args()
    held_back = options.endmessung or options.schreiben
    scores, mistakes = measure_all(held_back=held_back)
    print(table(scores))
    if not held_back:
        print("", *mistakes, sep="\n")
    if options.schreiben:
        README.write_text(readme_with(table(scores)), encoding="utf-8")


if __name__ == "__main__":
    main()
