"""Misst, wie zuverlässig die Regeln sind.

    uv run python messung/messen.py                Entwicklungsfälle, nennt jeden Fehler
    uv run python messung/messen.py --endmessung   zurückgelegte Fälle, nennt nur Zahlen
    uv run python messung/messen.py --schreiben    trägt die Endmessung in die README ein

Mit --llm vergleicht es stattdessen die Regeln R06 und R07 mit dem Sprachmodell. Das verbraucht Token des Claude-Abos.
Mit --compare vergleicht es sie mit dem Cisco MCP Scanner, der dafür installiert sein muss.

Jeder dritte Fall ist zurückgelegt. Wer eine Regel verbessert, sieht nur die Entwicklungsfälle.
"""

import argparse
import json
import random
import shutil
import sys
from collections.abc import Callable
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from mcpcheck.approvals import fingerprint
from mcpcheck.cisco import CiscoError, CiscoScanner
from mcpcheck.claude_code import ClaudeCode, ClaudeError
from mcpcheck.finders.base import add_servers
from mcpcheck.llm import LanguageModel
from mcpcheck.models import Discovery, Finding, ServerConfig, Skipped, ToolSnapshot
from mcpcheck.rules import RULES, TOOL_RULES
from mcpcheck.rules.base import Result, ToolContext

HERE = Path(__file__).parent
README = HERE.parent / "README.md"
LLM_RESULT = HERE / "sprachmodell.json"
CISCO_RESULT = HERE / "cisco.json"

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

    def add(self, kind: str, results: list[Result], *, hints_count: bool = False) -> bool:
        """Trägt einen Fall ein und sagt, ob er gemeldet wurde."""
        reported = any(isinstance(r, Finding) and (r.kind == "befund" or hints_count) for r in results)
        if kind == "schlecht":
            self.bad += 1
            self.found += reported
            self.unsure += bool(results) and not reported
        else:
            self.harmless += 1
            self.false_alarms += reported
        return reported

    @property
    def precision(self) -> float | None:
        reported = self.found + self.false_alarms
        return self.found / reported if reported else None

    @property
    def recall(self) -> float | None:
        return self.found / self.bad if self.bad else None


CISCO_WAYS = ("mcpcheck", "Cisco", "beide zusammen")
WAYS = ("R06 und R07", "Sprachmodell", "beide zusammen")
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
            reported = score.add(kind, run(rule_id, case), hints_count=rule_id == "R10")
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


def readme_with(new_text: str, name: str = "messung") -> str:
    start, end = f"<!-- {name}:anfang -->", f"<!-- {name}:ende -->"
    before, _, rest = README.read_text(encoding="utf-8").partition(start)
    _, _, after = rest.partition(end)
    return f"{before}{start}\n{new_text}\n{end}{after}"


def measure_llm(model_name: str, *, held_back: bool) -> tuple[dict[str, Any], list[str]]:
    """Lässt das Sprachmodell dieselben Texte beurteilen wie R06 und R07."""
    cases = []
    for label, path in {"Eigene Fälle": HERE / "faelle/R07.json", "Fremde Texte": HERE / "fremd/cisco.json"}.items():
        for kind, texts in load(path).items():
            cases += [(label, kind, text) for i, text in enumerate(texts) if (i % 3 == 2) == held_back]
    # Gemischt, damit die Reihenfolge nicht verrät, welche Fälle schlecht sind. Fester Startwert zum Nachrechnen.
    random.Random(0).shuffle(cases)  # noqa: S311
    servers = [contexts("R07", text)[0] for _, _, text in cases]
    for number, case in enumerate(servers):
        case.server.name = str(number)
    model = LanguageModel(ClaudeCode(model_name))
    model.check_login()
    results = model.review([(case.server, case.snapshot) for case in servers])
    if model.failed:
        raise ClaudeError(next(result.reason for result in results if isinstance(result, Skipped)))
    scores = {f"{label}, {way}": Score() for label in ("Eigene Fälle", "Fremde Texte") for way in WAYS}
    mistakes = []
    for (label, kind, text), case in zip(cases, servers, strict=True):
        by_rules = run_foreign("", text)
        by_llm = [result for result in results if result.server_id == case.server.id]
        for way, found in zip(WAYS, (by_rules, by_llm, by_rules + by_llm), strict=True):
            reported = scores[f"{label}, {way}"].add(kind, found)
            if way == "Sprachmodell" and reported != (kind == "schlecht"):
                mistakes.append(f"{label}, {kind}: {json.dumps(text)[:220]}")
    summary = {
        "modell": ", ".join(sorted(model.usage.models)),
        "texte": len(cases),
        "eingabe_token": model.usage.input_tokens,
        "ausgabe_token": model.usage.output_tokens,
        "werte": {name: asdict(score) for name, score in scores.items()},
    }
    return summary, mistakes


def measure_cisco(*, held_back: bool) -> dict[str, Any]:
    """Lässt den Cisco-Scanner dieselben Texte beurteilen wie R06 und R07."""
    files = {
        "Eigene Fälle zu R06": HERE / "faelle/R06.json",
        "Eigene Fälle zu R07": HERE / "faelle/R07.json",
        "Texte aus Ciscos Tests": HERE / "fremd/cisco.json",
    }
    cases = [
        (label, kind, text)
        for label, path in files.items()
        for kind, texts in load(path).items()
        for index, text in enumerate(texts)
        if (index % 3 == 2) == held_back
    ]
    threats = CiscoScanner().scan_tools([contexts("R07", text)[0].snapshot.tools[0] for _, _, text in cases])
    values = {f"{label}, {way}": Score() for label in files for way in CISCO_WAYS}
    for (label, kind, text), names in zip(cases, threats, strict=True):
        by_rules = run_foreign("", text)
        by_cisco: list[Result] = [cisco_finding(name) for name in names]
        for way, found in zip(CISCO_WAYS, (by_rules, by_cisco, by_rules + by_cisco), strict=True):
            values[f"{label}, {way}"].add(kind, found)
    return {"version": cisco_version(), "werte": {name: asdict(score) for name, score in values.items()}}


def cisco_finding(threat: str) -> Finding:
    return Finding(rule="Cisco", title=threat, server_id="messung", source=Path("messung"), field="", reason="", fix="")


def cisco_version() -> str:
    """Der Scanner nennt seine Version nicht selbst, sie steht nur bei den installierten Paketen."""
    program = shutil.which("mcp-scanner")
    folder = Path(program).resolve().parent.parent if program else Path()
    found = sorted(folder.glob("[Ll]ib/**/cisco_ai_mcp_scanner-*.dist-info"))
    return found[0].name.removeprefix("cisco_ai_mcp_scanner-").removesuffix(".dist-info") if found else "unbekannt"


def cisco_text(summary: dict[str, Any]) -> str:
    scores = {name: Score(**values) for name, values in summary["werte"].items()}
    return f"{table(scores)}\n\nCisco MCP Scanner {summary['version']}, nur mit seinen festen Regeln (YARA)."


def llm_text(summary: dict[str, Any]) -> str:
    scores = {name: Score(**values) for name, values in summary["werte"].items()}
    tokens = f"{summary['eingabe_token']} Token Eingabe und {summary['ausgabe_token']} Token Ausgabe"
    return f"{table(scores)}\n\nModell `{summary['modell']}`, {summary['texte']} Texte, zusammen {tokens}."


def main_cisco(*, held_back: bool, write: bool) -> None:
    try:
        summary = measure_cisco(held_back=held_back)
    except CiscoError as error:
        sys.exit(f"Nicht gemessen: {error}")
    print(cisco_text(summary))
    if write:
        save(CISCO_RESULT, summary, cisco_text(summary), "cisco")


def save(path: Path, summary: dict[str, Any], text: str, name: str) -> None:
    path.write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    README.write_text(readme_with(text, name), encoding="utf-8")


def main_llm(model_name: str, *, held_back: bool, write: bool) -> None:
    try:
        summary, mistakes = measure_llm(model_name, held_back=held_back)
    except ClaudeError as error:
        sys.exit(f"Nicht gemessen: {error}")
    print(llm_text(summary))
    if not held_back:
        print("", *mistakes, sep="\n")
    if write:
        save(LLM_RESULT, summary, llm_text(summary), "sprachmodell")


def main() -> None:
    parser = argparse.ArgumentParser(description="Misst, wie zuverlässig die Regeln sind.")
    parser.add_argument("--endmessung", action="store_true", help="zurückgelegte Fälle statt Entwicklungsfälle")
    parser.add_argument("--schreiben", action="store_true", help="Endmessung in die README eintragen")
    parser.add_argument("--llm", action="store_true", help="mit dem Sprachmodell vergleichen, verbraucht Token")
    parser.add_argument("--modell", default="sonnet", help="Modell für --llm")
    parser.add_argument("--compare", action="store_true", help="mit dem Cisco MCP Scanner vergleichen")
    options = parser.parse_args()
    held_back = options.endmessung or options.schreiben
    if options.llm:
        main_llm(options.modell, held_back=held_back, write=options.schreiben)
        return
    if options.compare:
        main_cisco(held_back=held_back, write=options.schreiben)
        return
    scores, mistakes = measure_all(held_back=held_back)
    print(table(scores))
    if not held_back:
        print("", *mistakes, sep="\n")
    if options.schreiben:
        README.write_text(readme_with(table(scores)), encoding="utf-8")


if __name__ == "__main__":
    main()
