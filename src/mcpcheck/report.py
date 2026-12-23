"""Macht aus einem Report lesbaren Text."""

from mcpcheck.models import Report


def printable(text: str) -> str:
    """Macht Steuer- und Formatzeichen sichtbar, damit fremde Texte das Terminal nicht verändern."""
    return "".join(c if c.isprintable() else c.encode("unicode_escape").decode() for c in text)


def render(report: Report) -> str:
    if not report.servers and not report.problems:
        return "Keine MCP-Server gefunden."
    lines = [f"{len(report.servers)} Server gefunden, nur Konfiguration geprüft (kein Server gestartet)", ""]
    for finding in report.findings:
        lines += [
            f"{finding.kind.upper()}  {finding.rule}  {printable(finding.server_id)}  {finding.title}",
            f"  Stelle: {printable(f'{finding.source}, Feld {finding.field}')}",
            f"  Grund:  {finding.reason}",
            f"  Lösung: {finding.fix}",
            "",
        ]
    for skipped in report.skipped:
        lines.append(f"NICHT GEPRÜFT  {skipped.rule}  {printable(skipped.server_id)}  {printable(skipped.reason)}")
    for problem in report.problems:
        lines.append(f"NICHT GEPRÜFT  {printable(f'{problem.source}: {problem.message}')}")
    if report.skipped or report.problems:
        lines.append("")
    lines.append(_summary(report))
    lines.append(f"Werkzeuge nicht geprüft ({report.not_checked[0]} bis {report.not_checked[-1]} folgen später)")
    return "\n".join(lines)


def _summary(report: Report) -> str:
    count = len(report.findings)
    if count:
        return "1 Befund" if count == 1 else f"{count} Befunde"
    if report.skipped or report.problems:
        return "Kein Befund, aber die Prüfung ist unvollständig"
    return "Bei der Konfiguration mit diesen Regeln nichts gefunden"
