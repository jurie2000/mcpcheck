"""R05: Startbefehl lädt Code nach und führt ihn aus."""

import re
from collections.abc import Iterator

from mcpcheck.launcher import program_name
from mcpcheck.models import ServerConfig
from mcpcheck.rules.base import Result, Rule

_SHELLS = {"sh", "bash", "zsh", "dash", "ksh", "cmd", "powershell", "pwsh"}
_DOWNLOAD = r"\b(?:curl|wget|iwr|irm|invoke-webrequest|invoke-restmethod|downloadstring|downloadfile)\b"
_RUN = r"(?:(?:ba|z|da|k)?sh|python[\d.]*|node|deno|perl|ruby|iex|invoke-expression)\b"
_PIPED = re.compile(
    rf"{_DOWNLOAD}[^;\n]{{0,2000}}\|\s*(?:sudo\s+(?:-\S+\s+)*)?(?:env\s+)?(?:/\S*/)?{_RUN}", re.IGNORECASE
)
_NESTED = re.compile(
    rf"(?:\b(?:(?:ba|z|da|k)?sh|source|eval|iex|invoke-expression)|(?:^|[\s;&])\.)\s+(?:[^;|\n]{{0,20}}?[(`]\s*|[^;|\n]{{0,80}}?\.){_DOWNLOAD}",
    re.IGNORECASE,
)
_SAVED = re.compile(
    rf"{_DOWNLOAD}[^;|\n]{{0,2000}}?(?:\s-o\s*|\s--output[ =]|\s-O\s*|>\s*)[\"']?([\w./~-]+)", re.IGNORECASE
)
# Ohne eigenen Namen speichern wget und curl -O unter dem letzten Teil der Adresse.
_SAVED_AS_URL = re.compile(r"\b(?:wget|curl\s+-\w*O)\b[^;|\n]{0,2000}?/([\w.-]+)[\"']?\s*(?=&&|;|\n)", re.IGNORECASE)
_RUN_ADDRESS = re.compile(r"^(?:run\s+)(?:-\S+\s+)*https?://")
_SCRIPT_DOWNLOAD = re.compile(
    r"\burlopen\b|\burlretrieve\b|\brequests\.get\b|\bhttpx\.get\b|\bfetch\(|\bhttps?\b['\")]*\.get\("
)
_SCRIPT_RUN = re.compile(r"\bexec\b|\beval\b|\bnew Function\b")


class RemoteCode(Rule):
    id = "R05"
    title = "Startbefehl führt nachgeladenen Code aus"
    reason = "Bei jedem Start läuft, was die Gegenseite gerade ausliefert. Prüfen lässt sich das vorher nicht."
    fix = "Programm einmal herunterladen, prüfen und fest installieren oder ein Paket mit fester Version nutzen."

    def check(self, server: ServerConfig) -> Iterator[Result]:
        if server.command is None:
            return
        program = program_name(server.command)
        script = " ".join(server.args)
        if (
            (program in _SHELLS and _shell_runs_download(script))
            or (
                re.fullmatch(r"python[\d.]*|node|deno|bun", program)
                and _SCRIPT_DOWNLOAD.search(script)
                and _SCRIPT_RUN.search(script)
            )
            or program == "deno"
            and _RUN_ADDRESS.search(script)
        ):
            yield self.finding(server, "args")


def _shell_runs_download(script: str) -> bool:
    if _PIPED.search(script) or _NESTED.search(script):
        return True
    for saved in [*_SAVED.finditer(script), *_SAVED_AS_URL.finditer(script)]:
        name = re.escape(saved[1])
        later = script[saved.end() :]
        if re.search(rf"(?:{_RUN}|\bsource|\bchmod\s+\S+|[;&]\s*\.)\s+[\"']?{name}|[;&]\s*[\"']?{name}", later):
            return True
    return False
