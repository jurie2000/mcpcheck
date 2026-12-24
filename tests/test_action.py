"""Prüft das Skript der GitHub Action so, wie GitHub es aufruft."""

import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).parent.parent
EXAMPLES = ROOT / "tests/beispiele"


class Run:
    def __init__(self, tmp_path: Path, folder: Path) -> None:
        (tmp_path / "temp").mkdir()
        self.summary_file, self.output_file = tmp_path / "summary", tmp_path / "output"
        home = tmp_path / "home"
        home.mkdir()
        # Eine Konfiguration des Rechners darf das Ergebnis nicht beeinflussen.
        (home / ".claude.json").write_text((EXAMPLES / "unsicher/.mcp.json").read_text())
        result = subprocess.run(
            ["bash", "--noprofile", "--norc", "-e", "-o", "pipefail", ROOT / "aktion/pruefen.sh"],
            env={
                "PATH": "/usr/bin:/bin",
                "HOME": str(home),
                "MCPCHECK": str(Path(sys.executable).parent / "mcpcheck"),
                "ORDNER": str(folder),
                "RUNNER_TEMP": str(tmp_path / "temp"),
                "GITHUB_STEP_SUMMARY": str(self.summary_file),
                "GITHUB_OUTPUT": str(self.output_file),
            },
            capture_output=True,
            text=True,
            check=False,
        )
        self.code, self.log = result.returncode, result.stdout + result.stderr
        self.summary = self.summary_file.read_text() if self.summary_file.exists() else ""

    @property
    def sarif(self) -> Path:
        return Path(self.output_file.read_text().strip().removeprefix("sarif="))


def test_unsafe_config_fails(tmp_path: Path) -> None:
    run = Run(tmp_path, EXAMPLES / "unsicher")
    assert run.code == 1, run.log
    assert "BEFUND  R01" in run.log and "BEFUND  R01" in run.summary
    assert "::error title=mcpcheck::" in run.log
    assert len(json.loads(run.sarif.read_text())["runs"][0]["results"]) == 5
    assert "k3in-echter-wert" not in run.log + run.summary


def test_clean_config_passes(tmp_path: Path) -> None:
    run = Run(tmp_path, EXAMPLES / "sauber")
    assert run.code == 0, run.log
    assert "::error" not in run.log
    assert json.loads(run.sarif.read_text())["runs"][0]["results"] == []


def test_unreadable_config_fails(tmp_path: Path) -> None:
    folder = tmp_path / "kaputt"
    folder.mkdir()
    (folder / ".mcp.json").write_text("{")
    run = Run(tmp_path, folder)
    assert run.code == 2
    assert "unvollständig" in run.log


def test_missing_folder_fails(tmp_path: Path) -> None:
    assert Run(tmp_path, tmp_path / "fehlt").code != 0


def test_config_cannot_send_commands_to_github(tmp_path: Path) -> None:
    folder = tmp_path / "boese"
    folder.mkdir()
    name = "x\n::set-env name=A::b\n##[add-path]c\n```\n# Überschrift"
    (folder / ".mcp.json").write_text(json.dumps({"mcpServers": {name: {"command": "npx", "args": ["-y", "a"]}}}))
    run = Run(tmp_path, folder)
    assert run.code == 1
    match = re.search(r"^::stop-commands::(\w{32,})\n(.*)^::\1::$", run.log, re.M | re.S)
    assert match and "add-path" in match[2] and run.log.count("add-path") == match[2].count("add-path")
    body = run.summary.splitlines()[2:]
    assert all(not line or line.startswith("    ") for line in body)


@pytest.mark.parametrize("file", ["action.yml", ".github/workflows/pruefen.yml"])
def test_foreign_actions_are_pinned_to_a_commit(file: str) -> None:
    uses = re.findall(r"uses: (\S+)", (ROOT / file).read_text())
    assert uses and all(name == "./" or re.search(r"@[0-9a-f]{40}$", name) for name in uses)


def test_action_passes_inputs_only_through_the_environment() -> None:
    text = (ROOT / "action.yml").read_text()
    for block in re.findall(r"run: (.*)", text):
        assert "${{" not in block
