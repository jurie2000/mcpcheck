import json
from pathlib import Path

import pytest
from typer.testing import CliRunner

from mcpcheck import cli
from mcpcheck.models import ServerConfig, ToolSnapshot

runner = CliRunner()


@pytest.fixture
def project(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setattr(Path, "home", lambda: tmp_path / "home")
    monkeypatch.chdir(tmp_path)
    return tmp_path


def config(project: Path, servers: dict[str, object]) -> None:
    (project / ".mcp.json").write_text(json.dumps({"mcpServers": servers}))


def test_list_hides_values(project: Path) -> None:
    config(
        project,
        {
            "a": {"command": "uvx", "args": ["x", "--token=geheim1"], "env": {"K": "geheim2"}},
            "b": {"url": "https://u:geheim3@example.com/?k=geheim4", "type": "http", "headers": {"A": "geheim5"}},
        },
    )
    result = runner.invoke(cli.app, ["list"])
    assert result.exit_code == 0
    assert "claude-code:project:a" in result.output
    assert "geheim" not in result.output


def test_list_escapes_control_characters(project: Path) -> None:
    config(project, {"x\x1b[2J\u202e": {"command": "uvx"}})
    output = runner.invoke(cli.app, ["list"]).output
    assert "\x1b" not in output and "\u202e" not in output


def test_broken_config_gives_exit_code_2(project: Path) -> None:
    (project / ".mcp.json").write_text("{")
    assert runner.invoke(cli.app, ["list"]).exit_code == 2


def test_tools_writes_json(project: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    config(project, {"a": {"command": "uvx", "args": ["x"]}})

    def fake(server: ServerConfig, settings: object) -> ToolSnapshot:
        return ToolSnapshot(server_id=server.id, protocol_version="2026-07-28", tools=[{"name": "t"}])

    monkeypatch.setattr(cli, "fetch_tools", fake)
    result = runner.invoke(cli.app, ["tools", "a", "--out", "a.json"])
    assert result.exit_code == 0
    assert json.loads((project / "a.json").read_text())["tools"] == [{"name": "t"}]


def test_ambiguous_name_needs_full_id(project: Path) -> None:
    config(project, {"a": {"command": "uvx"}})
    (project / "home").mkdir()
    (project / "home/.claude.json").write_text(json.dumps({"mcpServers": {"a": {"command": "npx"}}}))
    result = runner.invoke(cli.app, ["tools", "a"])
    assert result.exit_code == 2
    assert "claude-code:user:a" in result.output


def test_unknown_and_remote_servers_fail_clearly(project: Path) -> None:
    config(project, {"fern": {"type": "http", "url": "https://example.com"}})
    assert runner.invoke(cli.app, ["tools", "nix"]).exit_code == 2
    result = runner.invoke(cli.app, ["tools", "fern"])
    assert result.exit_code == 2
    assert "nicht geprüft" in result.output
