"""Stellt die eigenen Ergebnisse denen eines anderen Scanners gegenüber."""

from collections.abc import Iterable, Mapping

from mcpcheck.models import ComparedText, Finding

# Nur diese Regeln beurteilen einzelne Texte. Für R09 und R10 hat der Cisco-Scanner kein Gegenstück.
_TEXT_RULES = {"R06", "R07", "R08", "L01"}


def compare(server_id: str, findings: Iterable[Finding], cisco: Mapping[str, list[str]]) -> list[ComparedText]:
    """`cisco` nennt je Feld (`tools.NAME` oder `instructions`) die gemeldeten Gefahren."""
    own: dict[str, list[str]] = {field: [] for field in cisco}
    for finding in findings:
        if finding.server_id != server_id or finding.rule not in _TEXT_RULES:
            continue
        # Werkzeugnamen dürfen Punkte enthalten, deshalb zählt der längste passende.
        matches = [field for field in cisco if _belongs(finding.field, field)]
        if matches:
            label = finding.rule if finding.kind == "befund" else f"{finding.rule} (Hinweis)"
            labels = own[max(matches, key=len)]
            if label not in labels:
                labels.append(label)
    return [
        ComparedText(server_id=server_id, field=field, mcpcheck=own[field], cisco=threats)
        for field, threats in cisco.items()
    ]


def _belongs(field: str, text: str) -> bool:
    return field == text or field.startswith((f"{text}.", f"{text}["))
