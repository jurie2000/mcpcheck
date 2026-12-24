import json
from pathlib import Path
from typing import Any

import pytest
from typer.testing import CliRunner

from mcpcheck import cli
from mcpcheck.sarif import key_lines

runner = CliRunner()
UNSAFE = Path(__file__).parent / "beispiele/unsicher/.mcp.json"


@pytest.fixture
def repo(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    root = tmp_path / "repo"
    (root / ".git").mkdir(parents=True)
    monkeypatch.setattr(Path, "home", lambda: tmp_path / "home")
    monkeypatch.chdir(root)
    return root


def run(expected: int) -> dict[str, Any]:
    result = runner.invoke(cli.app, ["scan", "--sarif", "out.sarif"])
    assert result.exit_code == expected, result.output
    sarif: dict[str, Any] = json.loads(Path("out.sarif").read_text())
    assert sarif["version"] == "2.1.0"
    run_: dict[str, Any] = sarif["runs"][0]
    return run_


def place(result: dict[str, Any]) -> tuple[str, int]:
    location = result["locations"][0]["physicalLocation"]
    return location["artifactLocation"]["uri"], location["region"]["startLine"]


def test_findings_point_to_file_and_line(repo: Path) -> None:
    (repo / ".mcp.json").write_text(UNSAFE.read_text())
    results = run(1)["results"]
    assert {(r["ruleId"], r["level"], *place(r)) for r in results} == {
        ("R01", "error", ".mcp.json", 6),
        ("R02", "error", ".mcp.json", 5),
        ("R03", "error", ".mcp.json", 10),
        ("R04", "error", ".mcp.json", 12),
        ("R05", "error", ".mcp.json", 13),
    }


def test_never_contains_secret_values(repo: Path) -> None:
    (repo / ".mcp.json").write_text(UNSAFE.read_text())
    run(1)
    assert "k3in-echter-wert" not in Path("out.sarif").read_text()


def test_rules_are_described_once(repo: Path) -> None:
    (repo / ".mcp.json").write_text(
        json.dumps({"mcpServers": {n: {"command": "npx", "args": ["-y", n]} for n in ("a", "b")}})
    )
    run_ = run(1)
    rules = run_["tool"]["driver"]["rules"]
    assert [rule["id"] for rule in rules] == ["R02"]
    assert [result["ruleIndex"] for result in run_["results"]] == [0, 0]


def test_path_is_relative_to_git_root(repo: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    folder = repo / "mein projekt"
    folder.mkdir()
    (folder / ".mcp.json").write_text(UNSAFE.read_text())
    monkeypatch.chdir(folder)
    assert {place(r)[0] for r in run(1)["results"]} == {"mein%20projekt/.mcp.json"}


def test_file_outside_the_project_gets_absolute_address(repo: Path, tmp_path: Path) -> None:
    (tmp_path / "home").mkdir()
    (tmp_path / "home/.claude.json").write_text(UNSAFE.read_text())
    uri = (tmp_path / "home/.claude.json").as_uri()
    assert {place(r)[0] for r in run(1)["results"]} == {uri}


def test_clean_config_gives_empty_results(repo: Path) -> None:
    run_ = run(0)
    assert run_["results"] == []
    assert run_["invocations"][0]["executionSuccessful"] is True


def test_unreadable_file_is_a_notification_not_a_result(repo: Path) -> None:
    (repo / ".mcp.json").write_text("{")
    run_ = run(2)
    assert run_["results"] == []
    invocation = run_["invocations"][0]
    assert invocation["executionSuccessful"] is False
    assert "nicht lesbar" in invocation["toolExecutionNotifications"][0]["message"]["text"]


def test_control_characters_are_escaped(repo: Path) -> None:
    (repo / ".mcp.json").write_text(json.dumps({"mcpServers": {"x\u202e": {"command": "npx", "args": ["-y", "a"]}}}))
    assert "\u202e" not in run(1)["results"][0]["message"]["text"]


def test_unwritable_target_is_reported(repo: Path) -> None:
    result = runner.invoke(cli.app, ["scan", "--sarif", "fehlt/out.sarif"])
    assert result.exit_code == 2
    assert "fehlt/out.sarif" in result.output


def test_key_lines() -> None:
    text = '{\n "a.b": [1,\n  {"c": "}\\"\\n"},\n  "x"],\n "a.b2": null, "d": {},\n "e":\n  -1.5e3\n}'
    assert key_lines(text) == {
        (): 1,
        ("a.b",): 2,
        ("a.b", 0): 2,
        ("a.b", 1): 3,
        ("a.b", 1, "c"): 3,
        ("a.b", 2): 4,
        ("a.b2",): 5,
        ("d",): 5,
        ("e",): 6,
    }


@pytest.mark.parametrize("text", ["", "{", "[" * 100_000, '{"a" 1}', "{1: 2}"])
def test_key_lines_survives_broken_text(text: str) -> None:
    assert key_lines(text) == {}
