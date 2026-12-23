"""Zerlegt `docker run`, um Optionen, Image und Programmargumente zu unterscheiden."""

from dataclasses import dataclass

_SHORT_FLAGS = set("itdPq")
_LONG_FLAGS = {
    "--detach",
    "--init",
    "--interactive",
    "--no-healthcheck",
    "--oom-kill-disable",
    "--privileged",
    "--publish-all",
    "--quiet",
    "--read-only",
    "--rm",
    "--sig-proxy",
    "--tty",
}


@dataclass(frozen=True)
class Option:
    index: int
    name: str
    value: str


@dataclass(frozen=True)
class DockerRun:
    options: list[Option]
    image: str
    image_index: int


def parse_run(args: list[str]) -> DockerRun | None:
    """Gibt None zurück, wenn es kein vollständiges `docker run` ist. `index` zeigt auf den Wert in `args`."""
    start = 2 if args[:2] == ["container", "run"] else 1 if args[:1] == ["run"] else None
    if start is None:
        return None
    options = []
    position = start
    while position < len(args):
        arg = args[position]
        if arg == "--":
            position += 1
            break
        if not arg.startswith("-"):
            break
        name, separator, value = arg.partition("=")
        if not arg.startswith("--") and len(arg) > 1 and set(arg[1:]) <= _SHORT_FLAGS:
            pass
        elif not arg.startswith("--") and len(arg) > 2:
            options.append(Option(position, arg[:2], arg[2:].removeprefix("=")))
        elif separator:
            options.append(Option(position, name, value))
        elif arg in _LONG_FLAGS:
            options.append(Option(position, arg, ""))
        else:
            position += 1
            if position < len(args):
                options.append(Option(position, arg, args[position]))
        position += 1
    if position >= len(args):
        return None
    return DockerRun(options, args[position], position)
