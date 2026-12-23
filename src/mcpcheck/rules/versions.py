"""R02: Paket oder Image ohne feste Version."""

import re
from collections.abc import Iterator

from mcpcheck.docker_args import parse_run
from mcpcheck.launcher import UnsupportedLauncher, parse_launch, program_name, unwrap
from mcpcheck.models import ServerConfig
from mcpcheck.rules.base import Result, Rule

_EXACT = {
    "python": re.compile(r"[^=<>!~,]+===?[\w.+!-]+"),
    "node": re.compile(r"@?[^@]+@v?\d+\.\d+\.\d+([-+][\w.+-]+)?"),
}
_PACKAGE_RUNNERS = {"uvx", "npx", "bunx"}
_SUBCOMMAND_RUNNERS = {"uv": {"tool"}, "npm": {"exec", "x"}, "pnpm": {"dlx"}, "yarn": {"dlx"}, "bun": {"x"}}
_SHELLS = {"sh", "bash", "zsh", "dash", "ksh", "cmd", "powershell", "pwsh"}


class UnpinnedVersion(Rule):
    id = "R02"
    title = "Paket ohne feste Version"
    reason = "Beim nächsten Start kann ungeprüft eine neue, auch manipulierte Version laufen."
    fix = "Genaue Version angeben, etwa paket@1.2.3 bei npx und uvx oder image:1.2.3 bei Docker."

    def check(self, server: ServerConfig) -> Iterator[Result]:
        if server.command is None:
            return
        command, args = unwrap(server.command, server.args)
        program = program_name(command)
        if program in {"docker", "podman"}:
            run = parse_run(args)
            if run is None:
                yield self.skipped(server, "nur docker run wird verstanden")
            elif not _image_is_pinned(run.image):
                yield self.finding(server, "args")
        elif program in _PACKAGE_RUNNERS or (args and args[0] in _SUBCOMMAND_RUNNERS.get(program, ())):
            try:
                launch = parse_launch(command, args)
            except UnsupportedLauncher as error:
                yield self.skipped(server, str(error))
                return
            if _EXACT[launch.ecosystem].fullmatch(launch.package) is None:
                yield self.finding(server, "args")
        elif program == "pipx" or (program in _SHELLS and any(arg.startswith(("-", "/")) for arg in args)):
            yield self.skipped(server, "Startbefehl wird nicht verstanden")
        elif " " in command:
            yield self.skipped(server, "Startbefehl enthält Leerzeichen")


def _image_is_pinned(image: str) -> bool:
    """Ein Tag lässt sich zwar verschieben, gilt hier aber als bewusste Versionswahl."""
    if "@sha256:" in image:
        return True
    _, separator, tag = image.rpartition("/")[2].partition(":")
    return bool(separator) and tag != "latest"
