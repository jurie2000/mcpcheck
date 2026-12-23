"""Holt die Werkzeugliste eines lokalen Servers aus dem Container. Ruft nie ein Werkzeug auf."""

import os
import tempfile
from typing import TextIO

import anyio
from mcp import StdioServerParameters
from mcp.client.client import Client
from mcp.client.stdio import stdio_client

from mcpcheck.container import Sandbox, SandboxError, SandboxSettings
from mcpcheck.launcher import UnsupportedLauncher, parse_launch
from mcpcheck.models import ServerConfig, ToolSnapshot

_MAX_PAGES = 100
_MAX_ERROR_BYTES = 8192


class FetchError(RuntimeError):
    """Die Werkzeugliste ließ sich nicht abrufen."""


def fetch_tools(server: ServerConfig, settings: SandboxSettings) -> ToolSnapshot:
    if server.transport != "stdio" or server.command is None:
        raise FetchError("entfernte Server werden noch nicht unterstützt")
    with tempfile.TemporaryFile("w+", encoding="utf-8", errors="replace") as errlog:
        try:
            launch = parse_launch(server.command, server.args)
            with Sandbox(server, launch, settings) as sandbox:
                snapshot = anyio.run(_list_tools, server.id, sandbox.run_command(), settings.start_timeout, errlog)
        except (UnsupportedLauncher, SandboxError) as error:
            raise FetchError(str(error)) from error
        except TimeoutError as error:
            raise FetchError("Zeitlimit überschritten, der Server antwortet nicht") from error
        except Exception as error:
            detail = _last_line(errlog, server.args) or _describe(error)
            raise FetchError(f"Server liefert keine Werkzeugliste ({detail})") from error
    if not snapshot.tools:
        raise FetchError("Server nennt keine Werkzeuge, vielleicht braucht er einen echten Schlüssel oder Netz")
    return snapshot


async def _list_tools(server_id: str, command: list[str], timeout: float, errlog: TextIO) -> ToolSnapshot:
    # Docker braucht die Umgebung (z. B. DOCKER_HOST). Der Container sieht davon nichts.
    params = StdioServerParameters(command=command[0], args=command[1:], env=dict(os.environ))
    with anyio.fail_after(timeout):
        async with Client(stdio_client(params, errlog=errlog)) as client:
            tools = []
            cursor = None
            for _ in range(_MAX_PAGES):
                page = await client.list_tools(cursor=cursor)
                tools += [tool.model_dump(mode="json", by_alias=True, exclude_none=True) for tool in page.tools]
                cursor = page.next_cursor
                if cursor is None:
                    break
            else:
                raise FetchError("Werkzeugliste endet nicht")
            info = client.server_info
            return ToolSnapshot(
                server_id=server_id,
                protocol_version=client.protocol_version,
                server_name=info.name if info else None,
                server_version=info.version if info else None,
                instructions=client.instructions,
                tools=tools,
            )


def _describe(error: BaseException) -> str:
    while isinstance(error, BaseExceptionGroup):
        error = error.exceptions[0]
    return str(error) or type(error).__name__


def _last_line(errlog: TextIO, args: list[str]) -> str:
    """Letzte Fehlerzeile des Servers. Startargumente werden entfernt, sie können Schlüssel enthalten."""
    size = errlog.seek(0, os.SEEK_END)
    errlog.seek(max(0, size - _MAX_ERROR_BYTES))
    lines = [line for line in errlog.read().splitlines() if line.strip()]
    text = lines[-1].strip() if lines else ""
    for arg in args:
        for part in (arg, arg.partition("=")[2]):
            if len(part) >= 6:
                text = text.replace(part, "[Argument]")
    return text[:300]
