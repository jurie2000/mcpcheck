"""Prüft verbreitete MCP-Server im Container, um Fehlalarme im Alltag zu finden. Braucht Docker und Netz.

    uv run python messung/echte_server.py ORDNER

ORDNER nimmt die Werkzeuglisten auf. Was dort schon liegt, wird nicht noch einmal geladen.
"""

import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import messen

from mcpcheck.container import SandboxSettings
from mcpcheck.fetch import FetchError, fetch_tools
from mcpcheck.finders.base import add_servers
from mcpcheck.models import Discovery, Finding, ServerConfig, ToolSnapshot
from mcpcheck.rules import RULES, TOOL_RULES
from mcpcheck.rules.base import ToolContext

PARALLEL = 6


def load(server: ServerConfig, folder: Path) -> ToolSnapshot | str:
    path = folder / f"{server.name}.json"
    if path.exists():
        return ToolSnapshot.model_validate_json(path.read_text(encoding="utf-8"))
    try:
        snapshot = fetch_tools(server, SandboxSettings.from_env())
    except FetchError as error:
        return str(error)
    path.write_text(snapshot.model_dump_json(), encoding="utf-8")
    return snapshot


def main() -> None:
    folder = Path(sys.argv[1])
    folder.mkdir(parents=True, exist_ok=True)
    source = messen.HERE / "echte_server.json"
    found = Discovery()
    add_servers(messen.load(source)["mcpServers"], client="messung", scope="user", source=source, found=found)
    with ThreadPoolExecutor(PARALLEL) as pool:
        snapshots = list(pool.map(lambda server: load(server, folder), found.servers))
    checked = tools = 0
    for server, snapshot in zip(found.servers, snapshots, strict=True):
        results = [result for rule in RULES for result in rule.check(server)]
        if isinstance(snapshot, str):
            print(f"{server.name}: keine Werkzeugliste. {snapshot[:200]}")
        else:
            checked += 1
            tools += len(snapshot.tools)
            # Jeder Server steht für sich, sonst meldet R10 nur, dass hier sehr viele nebeneinander stehen.
            context = ToolContext(server=server, snapshot=snapshot)
            results += [result for rule in TOOL_RULES for result in rule.check(context)]
        for result in results:
            if isinstance(result, Finding):
                print(f"{server.name}: {result.kind} {result.rule} {result.field} {result.detail}")
    print(f"{checked} von {len(snapshots)} Servern mit {tools} Werkzeugen geprüft")


if __name__ == "__main__":
    main()
