"""R04: Entfernter Server ohne Verschlüsselung."""

import ipaddress
from collections.abc import Iterator
from typing import Literal
from urllib.parse import urlsplit

from mcpcheck.interpolate import literal
from mcpcheck.launcher import UnsupportedLauncher, parse_launch
from mcpcheck.models import ServerConfig
from mcpcheck.rules.base import Result, Rule

_BRIDGES = {"mcp-proxy", "mcp-remote", "supergateway"}


class UnencryptedTransport(Rule):
    id = "R04"
    title = "Verbindung ohne Verschlüsselung"
    reason = "Unterwegs kann jemand Anfragen, Schlüssel und Werkzeugbeschreibungen mitlesen oder verändern."
    fix = "Adresse mit https:// verwenden. Bietet der Server das nicht an, ihn nicht benutzen."

    def check(self, server: ServerConfig) -> Iterator[Result]:
        if server.url is not None:
            state = _judge(server.url)
            if state == "unverschlüsselt":
                yield self.finding(server, "url")
            elif state == "unklar":
                yield self.skipped(server, "Adresse hängt von einer Variablen ab oder ist ungültig")
        elif _is_bridge(server):
            for index, arg in enumerate(server.args):
                if "://" in arg and _judge(arg) == "unverschlüsselt":
                    yield self.finding(server, f"args[{index}]")


def _is_bridge(server: ServerConfig) -> bool:
    try:
        return server.command is not None and parse_launch(server.command, server.args).executable in _BRIDGES
    except UnsupportedLauncher:
        return False


def _judge(address: str) -> Literal["ok", "unverschlüsselt", "unklar"]:
    try:
        url = urlsplit(literal(address).strip())
        host = url.hostname
    except ValueError:
        return "unklar"
    if url.scheme in {"https", "wss"}:
        return "ok"
    if url.scheme not in {"http", "ws"} or not host:
        return "unklar"
    return "ok" if _is_local(host) else "unverschlüsselt"


def _is_local(host: str) -> bool:
    if host in {"localhost", "host.docker.internal"} or host.endswith(".localhost"):
        return True
    try:
        return ipaddress.ip_address(host).is_loopback
    except ValueError:
        return False
