import io
import sys
from pathlib import Path
from typing import Self

import pytest

from mcpcheck import fetch
from mcpcheck.container import SandboxSettings
from mcpcheck.fetch import FetchError, _last_line
from mcpcheck.models import ServerConfig

EMPTY_SERVER = "from mcp.server import MCPServer; MCPServer('leer').run()"


def test_last_line_hides_arguments() -> None:
    log = io.StringIO("Start\nungültig: --token=geheim123 (geheim123)\n\n")
    line = _last_line(log, ["--token=geheim123"])
    assert line.startswith("ungültig")
    assert "geheim123" not in line


def test_last_line_without_output() -> None:
    assert _last_line(io.StringIO(""), []) == ""


def test_empty_tool_list_is_not_a_clean_result(monkeypatch: pytest.MonkeyPatch) -> None:
    class NoDocker:
        def __init__(self, *args: object) -> None: ...
        def __enter__(self) -> Self:
            return self

        def __exit__(self, *args: object) -> None: ...
        def run_command(self) -> list[str]:
            return [sys.executable, "-c", EMPTY_SERVER]

    monkeypatch.setattr(fetch, "Sandbox", NoDocker)
    server = ServerConfig(
        name="s", client="c", scope="user", source=Path("x"), transport="stdio", command="uvx", args=["p"]
    )
    with pytest.raises(FetchError, match="keine Werkzeuge"):
        fetch.fetch_tools(server, SandboxSettings(start_timeout=20))
