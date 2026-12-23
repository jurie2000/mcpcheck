"""Gemeinsame Grundlage aller Regeln."""

from collections.abc import Iterator

from mcpcheck.models import Finding, ServerConfig, Skipped

Result = Finding | Skipped


class Rule:
    """Eine Prüfregel. Sie bekommt einen Server und liefert Ergebnisse, sonst nichts."""

    id: str
    title: str
    reason: str
    fix: str

    def check(self, server: ServerConfig) -> Iterator[Result]:
        raise NotImplementedError

    def finding(self, server: ServerConfig, field: str) -> Finding:
        return Finding(
            rule=self.id,
            title=self.title,
            server_id=server.id,
            source=server.source,
            field=field,
            reason=self.reason,
            fix=self.fix,
        )

    def skipped(self, server: ServerConfig, reason: str) -> Skipped:
        return Skipped(rule=self.id, server_id=server.id, reason=reason)
