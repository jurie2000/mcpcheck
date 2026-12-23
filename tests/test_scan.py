import json
from pathlib import Path

import pytest
from typer.testing import CliRunner

from mcpcheck.cli import app
from mcpcheck.finders import find_all
from mcpcheck.scan import scan

EXAMPLES = Path(__file__).parent / "beispiele"
runner = CliRunner()


@pytest.fixture(autouse=True)
def empty_home(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(Path, "home", lambda: tmp_path)


def test_unsafe_example_triggers_every_rule(tmp_path: Path) -> None:
    report = scan(find_all(tmp_path, EXAMPLES / "unsicher"))
    assert sorted(f.rule for f in report.findings) == ["R01", "R02", "R03", "R04", "R05"]


def test_clean_example_triggers_nothing(tmp_path: Path) -> None:
    report = scan(find_all(tmp_path, EXAMPLES / "sauber"))
    assert (report.findings, report.skipped) == ([], [])


def test_text_report(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(EXAMPLES / "unsicher")
    result = runner.invoke(app, ["scan"])
    assert result.exit_code == 1
    for part in ("R01", "env.GITHUB_TOKEN", "Lösung:", "4 Server", "5 Befunde", "Werkzeuge nicht geprüft"):
        assert part in result.output
    assert "k3in-echter-wert" not in result.output
    assert "/Users/beispiel" not in result.output


def test_clean_text_report_never_says_safe(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(EXAMPLES / "sauber")
    result = runner.invoke(app, ["scan"])
    assert result.exit_code == 0
    assert "mit diesen Regeln nichts gefunden" in result.output
    assert "Werkzeuge nicht geprüft" in result.output


def test_json_report(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(EXAMPLES / "unsicher")
    result = runner.invoke(app, ["scan", "--format", "json"])
    assert result.exit_code == 1
    data = json.loads(result.stdout)
    assert len(data["findings"]) == 5
    assert "k3in-echter-wert" not in result.stdout


def test_unreadable_config_gives_exit_code_2(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    (tmp_path / ".mcp.json").write_text("{")
    monkeypatch.chdir(tmp_path)
    result = runner.invoke(app, ["scan"])
    assert result.exit_code == 2
    assert "nichts gefunden" not in result.output


def test_no_servers(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(tmp_path)
    result = runner.invoke(app, ["scan"])
    assert result.exit_code == 0
    assert "Keine MCP-Server gefunden" in result.output
