import io

from mcpcheck.fetch import _last_line


def test_last_line_hides_arguments() -> None:
    log = io.StringIO("Start\nungültig: --token=geheim123 (geheim123)\n\n")
    line = _last_line(log, ["--token=geheim123"])
    assert line.startswith("ungültig")
    assert "geheim123" not in line


def test_last_line_without_output() -> None:
    assert _last_line(io.StringIO(""), []) == ""
