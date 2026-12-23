"""Gemeinsame Grundlage aller Regeln."""

from collections.abc import Iterator
from dataclasses import dataclass, field

from mcpcheck.approvals import Approval
from mcpcheck.models import Finding, ServerConfig, Skipped, ToolSnapshot

Result = Finding | Skipped


class BaseRule:
    """Was jede Regel über sich weiß, und wie sie Ergebnisse meldet."""

    id: str
    title: str
    reason: str
    fix: str

    def finding(self, server: ServerConfig, field: str, *, hint: bool = False, detail: str = "") -> Finding:
        return Finding(
            rule=self.id,
            kind="hinweis" if hint else "befund",
            title=self.title,
            server_id=server.id,
            source=server.source,
            field=field,
            reason=self.reason,
            fix=self.fix,
            detail=detail,
        )

    def skipped(self, server: ServerConfig, reason: str) -> Skipped:
        return Skipped(rule=self.id, server_id=server.id, reason=reason)


class Rule(BaseRule):
    """Prüft die Konfiguration eines Servers."""

    def check(self, server: ServerConfig) -> Iterator[Result]:
        raise NotImplementedError


@dataclass(frozen=True)
class ToolContext:
    """Alles, was eine Werkzeugregel wissen darf.

    `others` nennt die bekannten Werkzeugnamen anderer Server, `unknown` die Server ohne bekannte Werkzeuge.
    """

    server: ServerConfig
    snapshot: ToolSnapshot
    others: dict[str, list[str]] = field(default_factory=dict)
    unknown: list[str] = field(default_factory=list)
    approval: Approval | None = None


class ToolRule(BaseRule):
    """Prüft die Werkzeugliste eines gestarteten Servers."""

    def check(self, context: ToolContext) -> Iterator[Result]:
        raise NotImplementedError
