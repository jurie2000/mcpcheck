"""R03: Zugriff auf das ganze Benutzerverzeichnis oder die ganze Platte."""

import posixpath
import re
from collections.abc import Iterator

from mcpcheck.docker_args import Option, parse_run
from mcpcheck.launcher import program_name, unwrap
from mcpcheck.models import ServerConfig
from mcpcheck.rules.base import Result, Rule

_HOME_VARIABLES = {"~", "$HOME", "${HOME}", "%USERPROFILE%", "${USERPROFILE}", "$env:USERPROFILE"}
_BROAD = re.compile(r"/|/root|/(home|users)(/[^/]+)?|[a-z]:(/|/users(/[^/]+)?)?", re.IGNORECASE)
# Diese Namen meinen URL-Pfade, Trennzeichen oder den Startordner, keine Freigabe.
_OTHER_MEANING = re.compile(
    r"--(?:cwd|directory|project)|-{0,2}(?:.*[-_])?(?:prefix|route|url|uri|endpoint|separator|delimiter)"
    r"|-{0,2}(?:.*[-_])?(?:base|mount|root|url|path)[-_](?:path|prefix)",
    re.IGNORECASE,
)
_USUAL_ENV = {"HOME", "USERPROFILE", "PWD"}
_MOUNT_SOURCE = re.compile(r"([A-Za-z]:[\\/][^:]*|[^:]+):")


class BroadAccess(Rule):
    id = "R03"
    title = "Zugriff auf zu viele Dateien"
    reason = (
        "Der Server erreicht das ganze Benutzerverzeichnis oder die ganze Platte, auch Schlüssel und private Daten."
    )
    fix = "Nur den Projektordner freigeben, den der Server wirklich braucht."

    def check(self, server: ServerConfig) -> Iterator[Result]:
        if server.command is None:
            return
        command, args = unwrap(server.command, server.args)
        offset = len(server.args) - len(args)
        if program_name(command) in {"docker", "podman"}:
            # Pfade hinter dem Image liegen im Container. Nur eingebundene Ordner zählen.
            run = parse_run(args)
            for option in run.options if run else ():
                source = _mounted(option)
                if option.name == "--privileged" or source.endswith("docker.sock") or _is_broad(source):
                    yield self.finding(server, f"args[{offset + option.index}]")
            return
        previous = ""
        for index, arg in enumerate(args, offset):
            name, separator, value = arg.partition("=")
            option_name = name if separator else previous
            if not _OTHER_MEANING.fullmatch(option_name) and _any_broad(value if separator else arg):
                yield self.finding(server, f"args[{index}]")
            previous = arg if arg.startswith("-") else ""
        for name, value in server.env.items():
            if name not in _USUAL_ENV and not _OTHER_MEANING.fullmatch(name) and _any_broad(value):
                yield self.finding(server, f"env.{name}")


def _mounted(option: Option) -> str:
    if option.name in {"-v", "--volume"}:
        match = _MOUNT_SOURCE.match(option.value)
        return match[1] if match else ""
    if option.name == "--mount":
        parts = dict(part.partition("=")[::2] for part in option.value.split(","))
        return parts.get("src") or parts.get("source") or ""
    return ""


def _any_broad(value: str) -> bool:
    return any(_is_broad(part) for part in re.split(r"[,;]|(?<!^[A-Za-z]):(?!//)(?=[/~$])", value))


def _is_broad(path: str) -> bool:
    path = path.strip().removeprefix("file://").replace("\\", "/")
    if path.rstrip("/") in _HOME_VARIABLES:
        return True
    if not re.match(r"/|[A-Za-z]:(/|$)", path):
        return False
    normal = posixpath.normpath(path)
    return _BROAD.fullmatch(re.sub(r"^/+", "/", normal)) is not None
