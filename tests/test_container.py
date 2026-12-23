from pathlib import Path

from mcpcheck.container import PLACEHOLDER, Sandbox, SandboxSettings
from mcpcheck.launcher import parse_launch
from mcpcheck.models import ServerConfig


def make(settings: SandboxSettings | None = None) -> Sandbox:
    server = ServerConfig(
        name="s",
        client="claude-code",
        scope="project",
        source=Path(".mcp.json"),
        transport="stdio",
        command="uvx",
        args=["srv", "/Users/ich"],
        env={"API_KEY": "sk-geheim"},
    )
    return Sandbox(server, parse_launch(server.command or "", server.args), settings or SandboxSettings())


def test_server_runs_without_network_files_or_secrets() -> None:
    command = make().run_command()
    joined = " ".join(command)
    assert "--network none" in joined
    assert "--read-only" in command
    assert "--cap-drop ALL" in joined
    assert "no-new-privileges" in joined
    mounts = [command[i + 1] for i, part in enumerate(command) if part == "-v"]
    assert len(mounts) == 1 and mounts[0].endswith(":/opt/app:ro") and not mounts[0].startswith("/")
    assert "sk-geheim" not in joined
    assert f"API_KEY={PLACEHOLDER}" in command


def test_install_never_sees_env_or_arguments() -> None:
    joined = " ".join(make().install_command())
    assert "API_KEY" not in joined
    assert "/Users/ich" not in joined


def test_extra_docker_arguments_only_apply_to_install() -> None:
    sandbox = make(SandboxSettings(install_docker_args=("--network", "host")))
    assert "host" in sandbox.install_command()
    assert "host" not in sandbox.run_command()


def test_python_server_starts_in_writable_folder() -> None:
    command = make().run_command()
    assert command[command.index("-w") + 1] == "/tmp"


def test_extra_packages_are_installed() -> None:
    server = make()._server
    launch = parse_launch("uvx", ["--with", "pandas==2.0", "srv==1.0"])
    command = Sandbox(server, launch, SandboxSettings()).install_command()
    assert command[-2:] == ["srv==1.0", "pandas==2.0"]
    assert '"$@"' in " ".join(command)
