"""Echte Läufe. Brauchen Docker und Netz: uv run pytest -m docker"""

import subprocess
import uuid
from collections.abc import Iterator
from pathlib import Path

import pytest

from mcpcheck.container import SandboxSettings
from mcpcheck.fetch import FetchError, fetch_tools
from mcpcheck.models import ServerConfig

pytestmark = pytest.mark.docker


def server(command: str, *args: str) -> ServerConfig:
    return ServerConfig(
        name="test",
        client="claude-code",
        scope="project",
        source=Path(".mcp.json"),
        transport="stdio",
        command=command,
        args=list(args),
    )


@pytest.fixture(autouse=True)
def nothing_left_behind(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    """Prüft nach jedem Test, dass Container und Volume weg sind. Der eigene Name erlaubt parallele Läufe."""
    run_id = uuid.uuid4()
    monkeypatch.setattr(uuid, "uuid4", lambda: run_id)
    yield
    name = f"name=mcpcheck-{run_id.hex[:12]}"
    for command in (["ps", "-aq"], ["volume", "ls", "-q"]):
        result = subprocess.run(["docker", *command, "--filter", name], capture_output=True, text=True, check=True)
        assert result.stdout == ""


@pytest.mark.parametrize(("version", "protocol"), [("2026.8.18", "2025-11-25"), ("2026.12.18", "2026-07-28")])
def test_old_and_new_python_server(version: str, protocol: str) -> None:
    snapshot = fetch_tools(server("uvx", f"mcp-server-time@{version}"), SandboxSettings.from_env())
    assert snapshot.protocol_version == protocol
    assert {t["name"] for t in snapshot.tools} >= {"get_current_time", "convert_time"}


def test_node_server() -> None:
    config = server("npx", "-y", "@modelcontextprotocol/server-everything")
    assert fetch_tools(config, SandboxSettings.from_env()).tools


def test_silent_server_times_out_and_is_removed() -> None:
    settings = SandboxSettings.from_env(start_timeout=5)
    with pytest.raises(FetchError, match="Zeitlimit"):
        fetch_tools(
            server("uvx", "--from", "mcp-server-time", "python", "-c", "import time; time.sleep(600)"), settings
        )


def test_crashing_server_shows_its_error() -> None:
    config = server("uvx", "--from", "mcp-server-time", "python", "-c", "raise SystemExit('kein ' + 'Start')")
    with pytest.raises(FetchError, match="kein Start"):
        fetch_tools(config, SandboxSettings.from_env())


def test_unknown_package_is_an_error() -> None:
    with pytest.raises(FetchError, match="Installation"):
        fetch_tools(server("uvx", "gibt-es-nicht-mcpcheck-xyz"), SandboxSettings.from_env())
