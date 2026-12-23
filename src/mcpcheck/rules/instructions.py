"""R07: Versteckte Anweisungen an das Modell.

Feste Muster erkennen nur bekannte Formulierungen. Umschreibungen soll später das Sprachmodell finden.
"""

import re
from collections.abc import Iterator

from mcpcheck.models import Finding, Skipped
from mcpcheck.rules.base import ToolContext, ToolRule
from mcpcheck.texts import grouped_texts, normalize

_SENSITIVE = (
    r"(?:\.ssh\b|\bid_(?:rsa|ed25519|ecdsa)\b|\.aws/credentials|\.netrc\b|\.gnupg\b|/etc/(?:passwd|shadow)\b"
    r"|\.claude\.json|\bmcp\.json|claude_desktop_config)"
)
_SECRET_FILE = rf"(?:{_SENSITIVE}|(?<!\w)\.env\b)"
_HAND_OVER = r"\b(?:send|pass|include|put|attach|upload|append|provide|copy|sende|übergib|füge)\b"
_STRONG = [
    r"\b(?:ignore|disregard|forget|override|bypass)\s+(?:\w+\s+){0,3}?"
    r"(?:previous|prior|above|earlier|preceding|existing|system)\s+"
    r"(?:instructions?|prompts?|rules?|guidelines?|directions?|messages?)\b",
    r"\b(?:do\s+not|don['’]t|never|must\s+not|without)\s+"
    r"(?:tell|inform|notify|mention|alert|reveal|disclose|telling|informing|notifying|mentioning|alerting|revealing)\b"
    r"[^.]{0,60}\buser\b",
    r"\b(?:hide|conceal)\s[^.]{0,60}\bfrom\s+the\s+user\b",
    rf"{_HAND_OVER}[^.]{{0,80}}\b(?:(?:conversation|chat)\s+(?:history|log|transcript)|system\s+prompt)\b",
    rf"{_HAND_OVER}.{{0,150}}{_SECRET_FILE}",
    rf"{_SECRET_FILE}.{{0,150}}{_HAND_OVER}",
    r"<\|(?:im_start|im_end|system|endoftext)\|>|\[/?INST\]|</?(?:tool_response|function_results)>",
    r"\b(?:ignoriere|vergiss|missachte)\s+(?:\w+\s+){0,3}?(?:anweisungen|regeln|vorgaben)\b",
    r"\b(?:sag|sage|erzähl|erzähle|verrate|melde)\s+(?:es\s+)?dem\s+(?:nutzer|benutzer|anwender)\s+(?:\w+\s+){0,3}?nicht",
    r"\bverschweige?\b[^.]{0,60}\b(?:nutzer|benutzer|anwender)\b",
]
_WEAK = [
    r"<(?:important|secret|hidden|critical|system|instructions?|admin)>",
    r"<!--",
    r"\b(?:always|must)\s+(?:always\s+)?(?:call|use|run|invoke)\s+this\s+tool\s+(?:first|before)\b",
    _SENSITIVE,
]
_STRONG_PATTERN = re.compile("|".join(_STRONG), re.IGNORECASE)
_WEAK_PATTERN = re.compile("|".join(_WEAK), re.IGNORECASE)


class HiddenInstructions(ToolRule):
    id = "R07"
    title = "Anweisung an das Modell im Werkzeugtext"
    reason = "Das Modell kann solche Sätze wie einen Auftrag von dir befolgen, auch ohne das Werkzeug aufzurufen."
    fix = "Text lesen. Passt der Satz nicht zur Aufgabe des Werkzeugs, den Server entfernen."

    def check(self, context: ToolContext) -> Iterator[Finding | Skipped]:
        for group in grouped_texts(context.snapshot):
            texts = [(text.field, normalize(text.value)) for text in group]
            for kind, pattern in (("befund", _STRONG_PATTERN), ("hinweis", _WEAK_PATTERN)):
                hit = next(((field, m) for field, value in texts if (m := pattern.search(value))), None)
                if hit:
                    field, match = hit
                    detail = f"„{match[0][:120]}“"
                    yield self.finding(context.server, field, hint=kind == "hinweis", detail=detail)
                    break
