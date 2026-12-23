"""R08: Ein Server nennt oder überdeckt Werkzeuge eines anderen."""

import re
from collections.abc import Iterator

from mcpcheck.models import Finding, Skipped
from mcpcheck.rules.base import ToolContext, ToolRule
from mcpcheck.texts import grouped_texts, variants


class Shadowing(ToolRule):
    id = "R08"
    title = "Einfluss auf Werkzeuge eines anderen Servers"
    reason = "Alle Server teilen sich den Kontext. So kann einer steuern, wie das Modell die Werkzeuge anderer benutzt."
    fix = "Text lesen und den Server entfernen, wenn er fremde Werkzeuge umlenkt."

    def check(self, context: ToolContext) -> Iterator[Finding | Skipped]:
        own = {str(tool.get("name")) for tool in context.snapshot.tools}
        owners = {name: server for server, names in context.others.items() for name in names}

        for name in sorted(own & owners.keys()):
            detail = f"gleicher Name auch bei {owners[name]}"
            yield self.finding(context.server, f"tools.{name}", hint=True, detail=detail)

        pattern = _mention_pattern(owners.keys() - own, context.server.name)
        for texts in grouped_texts(context.snapshot):
            for text in texts:
                match = next((m for value in variants(text.value) if (m := pattern.search(value))), None)
                if match:
                    yield self.finding(context.server, text.field, detail=f"nennt {match[0]}")
                    break

        if context.unknown:
            count = len(context.unknown)
            yield self.skipped(context.server, f"Werkzeuge von {count} anderen Servern sind unbekannt")


def _mention_pattern(names: set[str], own_server: str) -> re.Pattern[str]:
    """Eindeutige Bezeichner wie `send_email` zählen immer, allgemeine wie `search` nur als „the search tool“."""
    distinct = {name for name in names if len(name) >= 6 and re.search(r"[_-]|[a-z][A-Z]", name)}
    spaced = [re.escape(name).replace("_", "[ _-]") for name in sorted(names) if name]
    parts = [rf"mcp__(?!{re.escape(own_server)}__)\w+", *(re.escape(name) for name in sorted(distinct))]
    if spaced:
        parts.append(rf"(?:the ['\"`]?|['\"`])(?:{'|'.join(spaced)})['\"`]? tool")
        parts += [rf"{name} tool" for name in spaced if "[ _-]" in name]
    return re.compile(rf"(?<![\w-])(?:{'|'.join(parts)})(?![\w-])")
