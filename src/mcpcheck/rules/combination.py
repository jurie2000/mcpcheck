"""R10: Riskante Kombination von Fähigkeiten.

Schätzt nur nach Werkzeugnamen und liefert deshalb immer Hinweise, nie Befunde.
"""

import re
from collections.abc import Iterator

from mcpcheck.models import Finding, Skipped
from mcpcheck.rules.base import ToolContext, ToolRule

_READ = {"read", "get", "list", "search", "query", "find", "download", "view", "open", "export"}
_READ |= {"execute", "extract", "dump", "retrieve"}
_WRITE = {"create", "add", "update", "post", "write", "reply"}
_WEB = {"fetch", "browse", "browser", "crawl", "scrape", "navigate", "http", "url", "web", "webpage", "goto", "extract"}
_SHARED = {"email", "emails", "mail", "mails", "inbox", "message", "messages", "issue", "issues", "comment"}
_SHARED |= {"comments", "pull", "gist", "channel", "discussion", "chat", "chats", "page", "pages"}
_PRIVATE = {"file", "files", "directory", "document", "documents", "note", "notes", "calendar", "contact"}
_PRIVATE |= {"contacts", "database", "table", "sql", "secret", "secrets", "clipboard", "email", "emails", "mail"}
_PRIVATE |= {"mails", "inbox", "message", "messages", "chat", "chats", "repository", "password", "passwords"}
_PRIVATE |= {"credentials"}
_SEND = {"send", "publish", "upload", "share", "webhook", "push", "tweet"}

_LABELS = {"fremd": "liest fremde Inhalte", "privat": "liest private Daten", "aussen": "sendet nach außen"}


class RiskyCombination(ToolRule):
    id = "R10"
    title = "Riskante Kombination von Fähigkeiten"
    reason = "Fremde Inhalte können das Modell anleiten, private Daten zu lesen und nach außen zu senden."
    fix = "Nicht alle drei Fähigkeiten zugleich aktivieren oder jeden Aufruf einzeln bestätigen."

    def check(self, context: ToolContext) -> Iterator[Finding | Skipped]:
        own = {context.server.id: [str(tool.get("name")) for tool in context.snapshot.tools]}
        for servers in (own, {**own, **context.others}):
            found = _by_ability(servers)
            if all(found.values()):
                if any(name.startswith(f"{context.server.id}/") for names in found.values() for name in names):
                    detail = "; ".join(f"{_LABELS[ability]}: {_shorten(names)}" for ability, names in found.items())
                    yield self.finding(context.server, "tools", hint=True, detail=detail)
                return


def _by_ability(servers: dict[str, list[str]]) -> dict[str, list[str]]:
    found: dict[str, list[str]] = {ability: [] for ability in _LABELS}
    for server, names in sorted(servers.items()):
        for name in sorted(set(names)):
            for ability in _abilities(name):
                found[ability].append(f"{server}/{name}")
    return found


def _abilities(name: str) -> set[str]:
    words = {word.lower() for word in re.findall(r"[A-Z]+(?=[A-Z][a-z])|[A-Z]?[a-z]+|[A-Z]+", name)}
    if "console" in words:
        return set()
    if {"get", "url"} <= words:
        # `get_project_url` nennt nur eine Adresse, ruft aber keine ab.
        words.remove("url")
    found = set()
    if words & _WEB:
        # Wer eine beliebige Adresse abruft, kann in der Adresse auch Daten verschicken.
        found |= {"fremd", "aussen"}
    if words & _READ and words & _SHARED:
        found.add("fremd")
    if words == {"read", "query"} or (words & _READ and words & _PRIVATE):
        found.add("privat")
    if words & _SEND or (words & _WRITE and words & _SHARED):
        found.add("aussen")
    return found


def _shorten(names: list[str]) -> str:
    return ", ".join(names[:3]) + (f" und {len(names) - 3} weitere" if len(names) > 3 else "")
