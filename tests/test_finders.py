import json
from pathlib import Path

from mcpcheck.finders import find_all


def write(path: Path, data: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(data if isinstance(data, str) else json.dumps(data))


def test_finds_every_scope(tmp_path: Path) -> None:
    home, project = tmp_path / "home", tmp_path / "projekt"
    project.mkdir()
    write(project / ".mcp.json", {"mcpServers": {"a": {"command": "uvx", "args": ["x"]}}})
    write(
        home / ".claude.json",
        {
            "mcpServers": {"b": {"type": "http", "url": "https://example.com/mcp"}},
            "projects": {
                str(project.resolve()): {"mcpServers": {"c": {"command": "npx"}}},
                "/anderes": {"mcpServers": {"d": {"command": "npx"}}},
            },
        },
    )
    write(
        home / "Library/Application Support/Claude/claude_desktop_config.json",
        {"mcpServers": {"e": {"command": "npx", "env": {"KEY": "geheim"}}}},
    )

    found = find_all(home, project)

    assert {s.id for s in found.servers} == {
        "claude-code:project:a",
        "claude-code:user:b",
        "claude-code:local:c",
        "claude-desktop:user:e",
    }
    assert {s.name: s.transport for s in found.servers}["b"] == "http"
    assert found.problems == []


def test_broken_file_does_not_hide_others(tmp_path: Path) -> None:
    write(tmp_path / ".mcp.json", "{kaputt")
    write(tmp_path / ".claude.json", {"mcpServers": {"ok": {"command": "uvx"}}})

    found = find_all(tmp_path, tmp_path)

    assert [s.name for s in found.servers] == ["ok"]
    assert [p.source.name for p in found.problems] == [".mcp.json"]


def test_invalid_entry_is_reported_without_values(tmp_path: Path) -> None:
    write(
        tmp_path / ".mcp.json",
        {"mcpServers": {"leer": {}, "falsch": {"command": ["geheim"]}, "ok": {"command": "uvx"}}},
    )

    found = find_all(tmp_path, tmp_path)

    assert [s.name for s in found.servers] == ["ok"]
    assert len(found.problems) == 2
    assert "geheim" not in str([p.message for p in found.problems])


def test_unexpected_shapes_are_reported(tmp_path: Path) -> None:
    write(tmp_path / ".mcp.json", [])
    write(tmp_path / ".claude.json", {"mcpServers": []})

    assert len(find_all(tmp_path, tmp_path).problems) == 2


def test_no_files(tmp_path: Path) -> None:
    found = find_all(tmp_path, tmp_path)
    assert (found.servers, found.problems) == ([], [])
