"""Macht aus einem Report lesbaren Text."""

from mcpcheck.models import Finding, Report


def printable(text: str) -> str:
    """Macht Steuer- und Formatzeichen sichtbar, damit fremde Texte das Terminal nicht verändern."""
    return "".join(c if c.isprintable() else c.encode("unicode_escape").decode() for c in text)


def render(report: Report) -> str:
    if not report.servers and not report.problems:
        return "Keine MCP-Server gefunden."
    if report.tools_checked:
        scope = f"davon {len(report.tools_checked)} im Container gestartet und Werkzeuge geprüft"
    else:
        scope = "nur Konfiguration geprüft (kein Server gestartet)"
    lines = [f"{len(report.servers)} Server gefunden, {scope}", ""]
    for finding in report.findings:
        lines += [*render_finding(finding), ""]
    for skipped in report.skipped:
        lines.append(f"NICHT GEPRÜFT  {skipped.rule}  {printable(skipped.server_id)}  {printable(skipped.reason)}")
    for problem in report.problems:
        lines.append(f"NICHT GEPRÜFT  {printable(f'{problem.source}: {problem.message}')}")
    if report.skipped or report.problems:
        lines.append("")
    lines.append(_summary(report))
    if report.tools_not_checked:
        lines.append(f"Werkzeuge nicht geprüft bei {len(report.tools_not_checked)} Servern")
        lines.append("Prüfen mit: mcpcheck scan --start NAME")
    return "\n".join(lines)


def render_finding(finding: Finding) -> list[str]:
    lines = [
        f"{finding.kind.upper()}  {finding.rule}  {printable(finding.server_id)}  {finding.title}",
        f"  Stelle: {printable(f'{finding.source}, Feld {finding.field}')}",
    ]
    if finding.detail:
        lines.append(f"  Detail: {printable(finding.detail)}")
    return [*lines, f"  Grund:  {finding.reason}", f"  Lösung: {finding.fix}"]


def _summary(report: Report) -> str:
    found = sum(finding.kind == "befund" for finding in report.findings)
    hints = len(report.findings) - found
    parts = []
    if found:
        parts.append("1 Befund" if found == 1 else f"{found} Befunde")
    if hints:
        parts.append("1 Hinweis" if hints == 1 else f"{hints} Hinweise")
    if parts:
        return ", ".join(parts)
    if report.skipped or report.problems:
        return "Kein Befund, aber die Prüfung ist unvollständig"
    return "Mit diesen Regeln nichts gefunden"
