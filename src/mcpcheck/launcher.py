"""Übersetzt `uvx`- und `npx`-Aufrufe in ein Paket, das sich im Container installieren lässt.

Alles Unbekannte wird abgelehnt statt geraten.
"""

import re
from dataclasses import dataclass
from typing import Literal

_PYTHON_PACKAGE = re.compile(r"([A-Za-z0-9][\w.-]*)(\[[\w,.-]+\])?((?:[=<>!~]=?=?[\w.*+!-]+,?)*)", re.ASCII)
_NODE_PACKAGE = re.compile(r"((?:@[a-z0-9~][\w.~-]*/)?[a-z0-9~][\w.~-]*)(?:@[\w.^~*+-]+)?", re.ASCII | re.IGNORECASE)
_EXECUTABLE = re.compile(r"[A-Za-z0-9_][\w.-]*", re.ASCII)


class UnsupportedLauncher(ValueError):
    """Der Startbefehl lässt sich nicht sicher übersetzen."""


@dataclass(frozen=True)
class Launch:
    ecosystem: Literal["python", "node"]
    package: str
    executable: str
    args: tuple[str, ...]


def parse_launch(command: str, args: list[str]) -> Launch:
    program = re.split(r"[/\\]", command)[-1].lower()
    program = re.sub(r"\.(exe|cmd)$", "", program)
    if program == "uvx":
        return _parse_uvx(args)
    if program == "npx":
        return _parse_npx(args)
    raise UnsupportedLauncher("nur uvx und npx werden bisher unterstützt")


def _split(args: list[str], value_options: set[str], flags: set[str]) -> tuple[str | None, list[str]]:
    """Trennt die Optionen des Startprogramms vom Rest."""
    package = None
    rest = list(args)
    while rest and rest[0].startswith("-"):
        option, separator, value = rest.pop(0).partition("=")
        if option in flags and not separator:
            continue
        if option not in value_options or package is not None:
            raise UnsupportedLauncher(f"Option {option} wird nicht unterstützt")
        if not separator:
            if not rest:
                raise UnsupportedLauncher(f"Option {option} ohne Wert")
            value = rest.pop(0)
        package = value
    if not rest:
        raise UnsupportedLauncher("kein Paket angegeben")
    return package, rest


def _parse_uvx(args: list[str]) -> Launch:
    package, rest = _split(args, {"--from"}, set())
    target = rest.pop(0)
    spec = package or target
    name, separator, version = spec.partition("@")
    if separator:
        spec = name if version == "latest" else f"{name}=={version}"
    match = _PYTHON_PACKAGE.fullmatch(spec)
    if match is None:
        raise UnsupportedLauncher("Paket kommt nicht von PyPI oder ist ungültig")
    return Launch("python", spec, _executable(target if package else match[1]), tuple(rest))


def _parse_npx(args: list[str]) -> Launch:
    package, rest = _split(args, {"-p", "--package"}, {"-y", "--yes"})
    target = rest.pop(0)
    spec = package or target
    match = _NODE_PACKAGE.fullmatch(spec)
    if match is None:
        raise UnsupportedLauncher("Paket kommt nicht von npm oder ist ungültig")
    return Launch("node", spec, _executable(target) if package else match[1], tuple(rest))


def _executable(name: str) -> str:
    if _EXECUTABLE.fullmatch(name) is None:
        raise UnsupportedLauncher("ungültiger Programmname")
    return name
