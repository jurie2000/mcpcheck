"""Kommandozeile."""

from enum import StrEnum
from pathlib import Path
from typing import Annotated

import typer

from mcpcheck.approvals import Approval, ApprovalError, ApprovalStore, fingerprint
from mcpcheck.container import SandboxSettings
from mcpcheck.fetch import FetchError, fetch_tools
from mcpcheck.finders import find_all
from mcpcheck.models import Discovery, Finding, Problem, ServerConfig, ToolSnapshot
from mcpcheck.report import printable, render, render_finding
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


@app.command("scan")
def scan_servers(
    output: Annotated[Format, typer.Option("--format", help="Ausgabeformat")] = Format.TEXT,
    start: Annotated[
        list[str] | None, typer.Option(metavar="NAME", help="Diesen Server im Container starten, mehrfach möglich")
    ] = None,
    start_all: Annotated[bool, typer.Option("--start-all", help="Alle lokalen Server im Container starten")] = False,
) -> None:
    """Prüft die Konfiguration aller MCP-Server und auf Wunsch ihre Werkzeuge.

    Exit-Code: 0 ohne Befund, 1 mit Befund, 2 wenn die Prüfung unvollständig blieb.
    """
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
    report = scan(found, snapshots, approved(found) if chosen else {}, failures)
    typer.echo(report.model_dump_json(indent=2, ensure_ascii=True) if output is Format.JSON else render(report))
    if report.incomplete:
        raise typer.Exit(2)
    if any(finding.kind == "befund" for finding in report.findings):
        raise typer.Exit(1)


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
    answer = typer.prompt(f"\nDiese {len(snapshot.tools)} Werkzeuge freigeben? [j/N]", default="n", show_default=False)
    if answer.strip().lower() not in {"j", "ja", "y", "yes"}:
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
