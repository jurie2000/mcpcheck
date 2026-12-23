"""R01: Schlüssel im Klartext."""

import re
from collections.abc import Iterator
from urllib.parse import parse_qsl, urlsplit

from mcpcheck.interpolate import literal
from mcpcheck.models import ServerConfig
from mcpcheck.rules.base import Result, Rule

_KNOWN_FORMATS = re.compile(
    r"\bgh[pousr]_[A-Za-z0-9]{30,}"
    r"|\bgithub_pat_\w{30,}"
    r"|\bglpat-[\w-]{20,}"
    r"|\bsk-[\w-]{20,}"
    r"|\bAKIA[A-Z0-9]{16}\b"
    r"|\bAIza[\w-]{35}"
    r"|\bxox[abeprs]-[\w-]{10,}"
    r"|\bhf_[A-Za-z0-9]{30,}"
    r"|\bnpm_[A-Za-z0-9]{36}"
    r"|\beyJ[\w-]{10,}\.eyJ[\w-]{10,}\.[\w-]+"
    r"|-----BEGIN [A-Z ]*PRIVATE KEY-----"
)
_WORD = re.compile(r"[A-Z]+(?=[A-Z][a-z])|[A-Z]?[a-z]+|[A-Z]+")
_SECRET_WORDS = {
    *("token", "secret", "password", "passwd", "pass", "passphrase", "pwd", "apikey", "pat"),
    *("credential", "credentials", "authorization", "cookie"),
}
_KEY_KINDS = {
    *("api", "access", "secret", "private", "auth", "service"),
    *("encryption", "signing", "master", "account"),
}
_VARIABLE = re.compile(r"\$\{[^}]*\}|\$\w+|%\w+%")
_PLACEHOLDER = re.compile(
    r"[<>]|your|changeme|change_me|example|placeholder|insert|replace|todo|xxx|dein|\.\.\.|\*\*\*", re.IGNORECASE
)
_PATH = re.compile(r"(~|\.{1,2}|[A-Za-z]:)?([/\\][\w. -]+)+")
_ASSIGNMENT = re.compile(r"-{0,2}([A-Za-z][\w.-]*)(?:=|:\s*)(.*)", re.DOTALL)

_SCRIPT_ASSIGNMENT = re.compile(r"(?:^|[\s;&])([A-Za-z_]\w*)=(\"[^\"]*\"|'[^']*'|[^\s;&|]+)")


class PlaintextSecret(Rule):
    id = "R01"
    title = "Schlüssel im Klartext"
    reason = "Wer die Datei lesen kann, etwa über Git oder ein Backup, kann den Schlüssel benutzen."
    fix = "Schlüssel aus der Datei nehmen (in Claude Code ${NAME} eintragen) und beim Anbieter ersetzen."

    def check(self, server: ServerConfig) -> Iterator[Result]:
        for name, value in server.env.items():
            if _is_secret(name, value):
                yield self.finding(server, f"env.{name}")
        for name, value in server.headers.items():
            if _is_secret(name, value):
                yield self.finding(server, f"headers.{name}")
        if server.url is not None and _is_secret("", server.url):
            yield self.finding(server, "url")
        previous = ""
        for index, arg in enumerate(server.args):
            if _is_secret(previous, arg) or _is_secret_assignment(arg):
                yield self.finding(server, f"args[{index}]")
            previous = arg if arg.startswith("-") and "=" not in arg else ""


def _is_secret_assignment(arg: str) -> bool:
    match = _ASSIGNMENT.fullmatch(arg)
    if match is not None and _is_secret(match[1], match[2]):
        return True
    # Ein Shell-Skript steht als ein einziges Argument da und kann mitten im Text Variablen setzen.
    return any(_is_secret(name, value.strip("\"'")) for name, value in _SCRIPT_ASSIGNMENT.findall(arg))


def _is_secret(name: str, value: str) -> bool:
    text = literal(value).strip()
    if _KNOWN_FORMATS.search(text) or _url_has_secret(text):
        return True
    return _names_secret(name) and _is_real_value(text)


def _names_secret(name: str) -> bool:
    words = [word.lower() for word in _WORD.findall(name)]
    if not words:
        return False
    return words[-1] in _SECRET_WORDS or (words[-1] == "key" and len(words) > 1 and words[-2] in _KEY_KINDS)


def _is_real_value(text: str) -> bool:
    text = re.sub(r"^(bearer|basic|token)\b\s*", "", text, flags=re.IGNORECASE)
    if len(text) < 6 or text.isdigit() or text.startswith("-") or "://" in text:
        return False
    harmless = _VARIABLE.fullmatch(text) or _PLACEHOLDER.search(text) or _PATH.fullmatch(text)
    return harmless is None


def _url_has_secret(text: str) -> bool:
    if "://" not in text:
        return False
    try:
        url = urlsplit(text)
        password = url.password or ""
    except ValueError:
        return False
    if password and _PLACEHOLDER.search(password) is None:
        return True
    return any(_names_secret(name) and _is_real_value(value) for name, value in parse_qsl(url.query))
