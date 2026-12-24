"""Kommandozeile."""

import json
from enum import StrEnum
from pathlib import Path
from typing import Annotated

import typer

from mcpcheck.approvals import Approval, ApprovalError, ApprovalStore, fingerprint
from mcpcheck.cisco import CiscoError, CiscoScanner
from mcpcheck.claude_code import ClaudeCode, ClaudeError
from mcpcheck.compare import compare
from mcpcheck.container import SandboxSettings
from mcpcheck.fetch import FetchError, fetch_tools
from mcpcheck.finders import find_all
from mcpcheck.llm import LanguageModel
from mcpcheck.models import Discovery, Finding, Problem, Report, ServerConfig, Skipped, ToolSnapshot
from mcpcheck.report import printable, render, render_finding
from mcpcheck.rules.base import Result
from mcpcheck.sarif import to_sarif
from mcpcheck.scan import check_tools, scan

app = typer.Typer(no_args_is_help=True, add_completion=False, pretty_exceptions_show_locals=False)


def fail(message: str) -> typer.Exit:
    typer.echo(f"Fehler: {printable(message)}", err=True)
    return typer.Exit(2)


def discover() -> Discovery:
    found = find_all(Path.home(), Path.cwd())
    for problem in found.problems:
        typer.echo(f"Problem: {printable(f'{problem.source}: {problem.message}')}", err=True)
    return found


class Format(StrEnum):
    TEXT = "text"
    JSON = "json"


class Other(StrEnum):
    CISCO = "cisco"


@app.command("scan")
def scan_servers(
    output: Annotated[Format, typer.Option("--format", help="Ausgabeformat")] = Format.TEXT,
    start: Annotated[
        list[str] | None, typer.Option(metavar="NAME", help="Diesen Server im Container starten, mehrfach möglich")
    ] = None,
    start_all: Annotated[bool, typer.Option("--start-all", help="Alle lokalen Server im Container starten")] = False,
    llm: Annotated[
        bool, typer.Option("--llm", help="Claude liest die Werkzeugtexte mit, verbraucht Token deines Claude-Abos")
    ] = False,
    llm_model: Annotated[str, typer.Option(help="Modell für --llm, so wie Claude Code es kennt")] = "sonnet",
    yes: Annotated[bool, typer.Option("--yes", help="Bei --llm ohne Rückfrage senden")] = False,
    other: Annotated[
        Other | None, typer.Option("--compare", help="Ergebnisse mit diesem installierten Scanner vergleichen")
    ] = None,
    sarif: Annotated[
        Path | None, typer.Option(metavar="DATEI", help="Bericht zusätzlich als SARIF in diese Datei schreiben")
    ] = None,
) -> None:
    """Prüft die Konfiguration aller MCP-Server und auf Wunsch ihre Werkzeuge.

    Exit-Code: 0 ohne Befund, 1 mit Befund, 2 wenn die Prüfung unvollständig blieb.
    """
    if llm and not start and not start_all:
        raise fail("--llm braucht --start NAME oder --start-all, denn es liest die Werkzeugtexte")
    if other and not start and not start_all:
        raise fail("--compare braucht --start NAME oder --start-all, denn es vergleicht die Werkzeugtexte")
    found = find_all(Path.home(), Path.cwd())
    chosen = [select(found.servers, name) for name in start or []]
    if start_all:
        chosen = [server for server in found.servers if server.transport == "stdio"]
    snapshots, failures = {}, {}
    for server in {server.id: server for server in chosen}.values():
        typer.echo(f"Starte {printable(server.id)} im Container ...", err=True)
        try:
            snapshots[server.id] = fetch_tools(server, SandboxSettings.from_env())
        except FetchError as error:
            failures[server.id] = str(error)
    model = LanguageModel(ClaudeCode(llm_model))
    more = ask_model(model, [s for s in found.servers if s.id in snapshots], snapshots, yes=yes) if llm else []
    report = scan(found, snapshots, approved(found) if chosen else {}, failures, more)
    report.incomplete = report.incomplete or model.failed
    if other:
        add_comparison(report, snapshots)
    typer.echo(report.model_dump_json(indent=2, ensure_ascii=True) if output is Format.JSON else render(report))
    if sarif:
        try:
            sarif.write_text(json.dumps(to_sarif(report, Path.cwd()), indent=2) + "\n", encoding="utf-8")
        except OSError as error:
            raise fail(f"{sarif} ist nicht beschreibbar ({type(error).__name__})") from None
    if report.incomplete:
        raise typer.Exit(2)
    if any(finding.kind == "befund" for finding in report.findings):
        raise typer.Exit(1)


def add_comparison(report: Report, snapshots: dict[str, ToolSnapshot]) -> None:
    for server_id, snapshot in snapshots.items():
        try:
            report.comparison += compare(server_id, report.findings, CiscoScanner().scan(snapshot))
        except CiscoError as error:
            report.skipped.append(Skipped(rule="Cisco", server_id=server_id, reason=str(error)))
            report.incomplete = True


def ask_model(
    model: LanguageModel, servers: list[ServerConfig], snapshots: dict[str, ToolSnapshot], *, yes: bool
) -> list[Result]:
    """Fragt vor dem Senden nach. Alles hier geht auf die Fehlerausgabe, damit JSON auf der Ausgabe gültig bleibt."""
    plan = model.plan([(server, snapshots[server.id]) for server in servers])
    if not plan.requests:
        return list(plan.skipped)
    try:
        model.check_login()
    except ClaudeError as error:
        model.failed = True
        return [model.skipped(server, str(error)) for server in servers]
    requests = "1 Anfrage" if len(plan.requests) == 1 else f"{len(plan.requests)} Anfragen"
    typer.echo(
        f"Die Werkzeugtexte gehen über Claude Code an Anthropic: {requests}, etwa {plan.tokens} Token.", err=True
    )
    typer.echo("Das zählt auf die Nutzungslimits deines Claude-Abos.", err=True)
    if not yes and not confirmed("Senden? [j/N]"):
        return [model.skipped(server, "Senden an das Sprachmodell nicht bestätigt") for server in servers]
    results = model.run(plan)
    names = ", ".join(sorted(model.usage.models)) or "unbekanntes Modell"
    typer.echo(f"Verbraucht: {model.usage.total} Token ({printable(names)})", err=True)
    return results


def confirmed(question: str) -> bool:
    try:
        answer = typer.prompt(question, default="n", show_default=False, err=True)
    except typer.Abort:
        return False
    return str(answer).strip().lower() in {"j", "ja", "y", "yes"}


@app.command()
def approve(name: Annotated[str, typer.Argument(help="Name oder vollständige Kennung aus `mcpcheck list`")]) -> None:
    """Zeigt die Werkzeuge eines Servers und gibt sie nach Rückfrage frei. Spätere Änderungen meldet `scan`."""
    found = discover()
    server = select(found.servers, name)
    known = approved(found)
    if any(problem.source == store().path for problem in found.problems):
        raise fail(f"{store().path} ist nicht lesbar")
    snapshot = fetch(server)
    if snapshot.instructions:
        show_text("Serveranweisungen", snapshot.instructions)
    for tool in snapshot.tools:
        show_text(str(tool.get("name")), str(tool.get("description") or "(keine Beschreibung)"))
    for result in check_tools(server, found, {server.id: snapshot}, known):
        if isinstance(result, Finding):
            typer.echo("\n".join(["", *render_finding(result)]))
    if not confirmed(f"\nDiese {len(snapshot.tools)} Werkzeuge freigeben? [j/N]"):
        typer.echo("Nicht freigegeben")
        raise typer.Exit(1)
    try:
        store().put(server, fingerprint(snapshot))
    except (ApprovalError, OSError) as error:
        raise fail(str(error)) from None
    typer.echo("Freigegeben")


def show_text(title: str, text: str) -> None:
    typer.echo(f"\n{printable(title)}")
    for line in text.splitlines():
        typer.echo(f"  {printable(line)}")


def store() -> ApprovalStore:
    return ApprovalStore(Path.home() / ".config/mcpcheck/approvals.json")


def approved(found: Discovery) -> dict[str, Approval]:
    """Lädt alle Freigaben. Eine kaputte Datei wird als Problem gemeldet und nicht wie „nie freigegeben“ behandelt."""
    try:
        pairs = [(server.id, store().get(server)) for server in found.servers]
    except ApprovalError as error:
        found.problems.append(Problem(source=store().path, message=str(error)))
        return {}
    return {server_id: approval for server_id, approval in pairs if approval is not None}


@app.command("list")
def list_servers() -> None:
    """Zeigt alle konfigurierten MCP-Server. Startet keinen davon."""
    found = discover()
    for server in found.servers:
        typer.echo(f"{printable(server.id)}  {server.transport}  {printable(str(server.source))}")
    typer.echo(f"{len(found.servers)} Server gefunden, keiner gestartet")
    if found.problems:
        raise typer.Exit(2)


@app.command()
def tools(
    name: Annotated[str, typer.Argument(help="Name oder vollständige Kennung aus `mcpcheck list`")],
    out: Annotated[Path | None, typer.Option(help="JSON in diese Datei schreiben")] = None,
) -> None:
    """Startet einen lokalen Server im Container und gibt seine Werkzeugliste als JSON aus."""
    server = select(discover().servers, name)
    snapshot = fetch(server)
    text = snapshot.model_dump_json(indent=2, ensure_ascii=True)
    if out is None:
        typer.echo(text)
    else:
        out.write_text(text + "\n", encoding="utf-8")
        typer.echo(f"{len(snapshot.tools)} Werkzeuge gespeichert: {out}")


def fetch(server: ServerConfig) -> ToolSnapshot:
    try:
        return fetch_tools(server, SandboxSettings.from_env())
    except FetchError as error:
        raise fail(f"Werkzeuge nicht geprüft: {error}") from None


def select(servers: list[ServerConfig], name: str) -> ServerConfig:
    matches = [s for s in servers if s.id == name] or [s for s in servers if s.name == name]
    if not matches:
        raise fail(f"Server {name} nicht gefunden")
    if len(matches) > 1:
        raise fail(f"Name ist mehrdeutig, bitte Kennung angeben: {', '.join(s.id for s in matches)}")
    return matches[0]
