"""Wendet alle Regeln auf alle gefundenen Server an."""

from collections.abc import Mapping, Sequence

from mcpcheck.approvals import Approval
from mcpcheck.models import Discovery, Finding, Report, ServerConfig, Skipped, ToolSnapshot
from mcpcheck.rules import RULES, TOOL_RULES
from mcpcheck.rules.base import Result, ToolContext


def scan(
    found: Discovery,
    snapshots: Mapping[str, ToolSnapshot] | None = None,
    approvals: Mapping[str, Approval] | None = None,
    failures: Mapping[str, str] | None = None,
    more_results: Sequence[Result] = (),
) -> Report:
    """`snapshots`, `approvals` und `failures` sind nach Serverkennung sortiert.

    `more_results` nimmt Ergebnisse auf, die nicht aus den eingebauten Regeln stammen.
    """
    snapshots, approvals, failures = snapshots or {}, approvals or {}, failures or {}
    results: list[Result] = [result for server in found.servers for rule in RULES for result in rule.check(server)]
    for server in found.servers:
        if server.id in snapshots:
            results += check_tools(server, found, snapshots, approvals)
        elif server.id in failures:
            rules = f"{TOOL_RULES[0].id}-{TOOL_RULES[-1].id}"
            results.append(Skipped(rule=rules, server_id=server.id, reason=failures[server.id]))
    results += more_results
    return Report(
        servers=[server.id for server in found.servers],
        tools_checked=[server.id for server in found.servers if server.id in snapshots],
        tools_not_checked=[server.id for server in found.servers if server.id not in snapshots],
        findings=_without_repeats([result for result in results if isinstance(result, Finding)]),
        skipped=[result for result in results if isinstance(result, Skipped)],
        problems=found.problems,
        incomplete=bool(found.problems or failures),
    )


def check_tools(
    server: ServerConfig,
    found: Discovery,
    snapshots: Mapping[str, ToolSnapshot],
    approvals: Mapping[str, Approval],
) -> list[Result]:
    others: dict[str, list[str]] = {}
    unknown = []
    for other in found.servers:
        if other.id == server.id:
            continue
        if other.id in snapshots:
            others[other.id] = [str(tool.get("name")) for tool in snapshots[other.id].tools]
        elif other.id in approvals:
            others[other.id] = list(approvals[other.id].tools)
        else:
            unknown.append(other.id)
    context = ToolContext(server, snapshots[server.id], others, unknown, approvals.get(server.id))
    return [result for rule in TOOL_RULES for result in rule.check(context)]


def _without_repeats(findings: list[Finding]) -> list[Finding]:
    """Eine Kombination mehrerer Server fällt bei jedem Beteiligten auf, soll aber nur einmal im Bericht stehen."""
    seen = set()
    result = []
    for finding in findings:
        if finding.field == "tools":
            if (finding.rule, finding.detail) in seen:
                continue
            seen.add((finding.rule, finding.detail))
        result.append(finding)
    return result
