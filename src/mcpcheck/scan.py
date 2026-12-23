"""Wendet alle Regeln auf alle gefundenen Server an."""

from mcpcheck.models import Discovery, Finding, Report, Skipped
from mcpcheck.rules import RULES

_LATER_RULES = ["R06", "R07", "R08", "R09", "R10"]


def scan(found: Discovery) -> Report:
    results = [result for server in found.servers for rule in RULES for result in rule.check(server)]
    return Report(
        servers=[server.id for server in found.servers],
        findings=[result for result in results if isinstance(result, Finding)],
        skipped=[result for result in results if isinstance(result, Skipped)],
        problems=found.problems,
        not_checked=_LATER_RULES,
    )
