import pytest

from mcpcheck.launcher import Launch, UnsupportedLauncher, parse_launch


@pytest.mark.parametrize(
    ("command", "args", "expected"),
    [
        ("uvx", ["srv"], Launch("python", "srv", "srv", ())),
        ("uvx", ["srv@1.0", "--x"], Launch("python", "srv==1.0", "srv", ("--x",))),
        ("uvx", ["srv@latest"], Launch("python", "srv", "srv", ())),
        ("uvx", ["srv[cli]==2.1"], Launch("python", "srv[cli]==2.1", "srv", ())),
        ("uvx", ["--from", "paket==1", "befehl", "a"], Launch("python", "paket==1", "befehl", ("a",))),
        ("/opt/homebrew/bin/uvx", ["srv"], Launch("python", "srv", "srv", ())),
        ("npx", ["-y", "@s/p@1.0", "/tmp"], Launch("node", "@s/p@1.0", "@s/p", ("/tmp",))),
        ("npx", ["p"], Launch("node", "p", "p", ())),
        ("npx", ["-y", "--package=p@2", "bin"], Launch("node", "p@2", "bin", ())),
        ("cmd", ["/c", "npx", "-y", "p"], Launch("node", "p", "p", ())),
        ("uv", ["tool", "run", "srv"], Launch("python", "srv", "srv", ())),
        ("npm", ["exec", "--", "p", "-x"], Launch("node", "p", "p", ("-x",))),
        ("npx.cmd", ["-y", "p"], Launch("node", "p", "p", ())),
    ],
)
def test_supported(command: str, args: list[str], expected: Launch) -> None:
    assert parse_launch(command, args) == expected


@pytest.mark.parametrize(
    ("command", "args"),
    [
        ("node", ["server.js"]),
        ("uvx", []),
        ("uvx", ["--from", "paket"]),
        ("uvx", ["--index-url", "https://example.com", "srv"]),
        ("uvx", ["--from", "git+https://example.com/x", "srv"]),
        ("uvx", ["--from", "-rboese.txt", "srv"]),
        ("uvx", ["--from", "paket", "../../bin/sh"]),
        ("npx", ["-y", "https://example.com/x.tgz"]),
        ("npx", ["-y", "./lokal"]),
        ("npx", ["-y", "nutzer/repo"]),
        ("npx", ["-c", "echo hi"]),
    ],
)
def test_unsupported(command: str, args: list[str]) -> None:
    with pytest.raises(UnsupportedLauncher):
        parse_launch(command, args)
