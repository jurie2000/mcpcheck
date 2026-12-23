"""R09: Werkzeugdefinition hat sich seit der Freigabe geändert."""

from collections.abc import Iterator

from mcpcheck.approvals import fingerprint
from mcpcheck.models import Finding, Skipped
from mcpcheck.rules.base import ToolContext, ToolRule


class ChangedDefinition(ToolRule):
    id = "R09"
    title = "Seit deiner Freigabe geändert"
    reason = "Ein Server kann nach der Freigabe andere Anweisungen ausliefern als die, die du geprüft hast."
    fix = "Änderung ansehen und mit mcpcheck approve neu freigeben oder den Server entfernen."

    def check(self, context: ToolContext) -> Iterator[Finding | Skipped]:
        if context.approval is None:
            yield self.skipped(context.server, "keine Freigabe gefunden, anlegen mit mcpcheck approve")
            return
        current = fingerprint(context.snapshot)
        if current.instructions != context.approval.instructions:
            yield self.finding(context.server, "instructions", detail="Serveranweisungen geändert")
        for name, digest in current.tools.items():
            approved = context.approval.tools.get(name)
            if approved != digest:
                detail = "neues Werkzeug" if approved is None else "Definition geändert"
                yield self.finding(context.server, f"tools.{name}", detail=detail)
