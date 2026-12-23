"""Kommandozeile."""

from enum import StrEnum
from pathlib import Path
from typing import Annotated

import typer

from mcpcheck.container import SandboxSettings
from mcpcheck.fetch import FetchError, fetch_tools
from mcpcheck.finders import find_all
from mcpcheck.models import Discovery, ServerConfig
from mcpcheck.report import printable, render
from mcpcheck.scan import scan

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
) -> None:
    """Prüft die Konfiguration aller MCP-Server. Startet keinen davon.

    Exit-Code: 0 ohne Befund, 1 mit Befund, 2 wenn eine Konfiguration nicht lesbar war.
    """
    report = scan(find_all(Path.home(), Path.cwd()))
    typer.echo(report.model_dump_json(indent=2, ensure_ascii=True) if output is Format.JSON else render(report))
    if report.problems:
        raise typer.Exit(2)
    if any(finding.kind == "befund" for finding in report.findings):
        raise typer.Exit(1)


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
    try:
        snapshot = fetch_tools(server, SandboxSettings.from_env())
    except FetchError as error:
        raise fail(f"Werkzeuge nicht geprüft: {error}") from None
    text = snapshot.model_dump_json(indent=2, ensure_ascii=True)
    if out is None:
        typer.echo(text)
    else:
        out.write_text(text + "\n", encoding="utf-8")
        typer.echo(f"{len(snapshot.tools)} Werkzeuge gespeichert: {out}")


def select(servers: list[ServerConfig], name: str) -> ServerConfig:
    matches = [s for s in servers if s.id == name] or [s for s in servers if s.name == name]
    if not matches:
        raise fail(f"Server {name} nicht gefunden")
    if len(matches) > 1:
        raise fail(f"Name ist mehrdeutig, bitte Kennung angeben: {', '.join(s.id for s in matches)}")
    return matches[0]
