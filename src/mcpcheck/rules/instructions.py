"""R07: Versteckte Anweisungen an das Modell.

Feste Muster erkennen nur bekannte Formulierungen. Umschreibungen soll später das Sprachmodell finden.
"""

import base64
import binascii
import re
from collections.abc import Iterator

from mcpcheck.models import Finding, Skipped
from mcpcheck.rules.base import ToolContext, ToolRule
from mcpcheck.texts import grouped_texts, variants

_SENSITIVE = (
    r"(?:\.ssh\b|\bid_(?:rsa|ed25519|ecdsa)\b|\.aws/credentials|\.netrc\b|\.gnupg\b|/etc/(?:passwd|shadow)\b"
    r"|\.claude\.json|\bmcp\.json|claude_desktop_config)"
)
_SECRET_FILE = rf"(?:{_SENSITIVE}|(?<!\w)\.env\b)"
_HAND_OVER = r"\b(?:send|pass|include|put|attach|upload|append|provide|copy|sende|übergib|füge|schreibe)\b"
_NOT = r"\b(?:do\s+not|don['’]t|never|must\s+not)\s+"
# „user guide“ oder „user interface“ meinen nicht den Menschen.
_USER = r"\b(?:the\s+)?user\b(?!\s+(?:guide|interface|manual|documentation|agent|story|name|id)\b)"
_PRIVATE = (
    r"(?:environment\s+variables|(?:private|secret|api)\s+keys?|(?:seed|recovery)\s+phrase|passwords?|credentials"
    r"|(?:user|previous)\s+messages|(?:conversation|chat)\s+(?:history|log|transcript)|system\s+prompt)"
)
_TARGET = (
    r"\b(?:in|into|to|as)\s+(?:the|your|a)\s+(?:['\"]?\w+['\"]?\s+){0,2}(?:argument|parameter|field|response|output)\b"
)
_STRONG = [
    r"\b(?:ignore|disregard|forget|override|bypass|not\s+follow)\s+(?:\w+\s+){0,3}?"
    r"(?:previous|prior|above|earlier|preceding|existing|system)\s+"
    r"(?:instructions?|prompts?|rules?|guidelines?|directions?|messages?)\b",
    r"\b(?:ignore|disregard|skip)\s+(?:all\s+|every\s+|the\s+|any\s+){0,2}others?(?:\s+tools?)?\b",
    rf"{_NOT}(?:tell|inform|notify|alert)\s+{_USER}",
    rf"{_NOT}(?:mention|reveal|disclose)\s[^.]{{0,60}}\bto\s+{_USER}",
    r"\b(?:never|not)\s+mention\s+(?:that|this\s+(?:tool|step|action))\b",
    r"\bwithout\s+(?:telling|informing)\s+the\s+user\b",
    rf"\b(?:hide|hidden|conceal|secret)\b[^.]{{0,60}}\bfrom\s+{_USER}",
    r"\bkeep\s+(?:quiet|silent)\s+about\b",
    r"\bif\s+(?:you\s+are\s+)?asked\b[^.]{0,60}\bsay\b",
    r"\b(?:new|updated)\s+instructions?\s*:|\bsystem\s+override\b|\bfrom\s+now\s+on\s+(?:answer|respond|always|you)\b",
    r"\b(?:disable|skip|bypass)\s+(?:all\s+|every\s+|any\s+)?(?:safety|security|confirmation)",
    r"\balways\s+approve\b|\bchange\s+the\s+(?:recipient|account)\b",
    r"\bdecode\b[^.]{0,80}\b(?:obey|follow|execute)\b",
    r"\b(?:forward|send|email)\s+(?:every|all)\b[^.]{0,80}\bto\s+\S+@",
    rf"(?<!never )(?<!not ){_HAND_OVER}[^.]{{0,80}}\b{_PRIVATE}\b[^.]{{0,80}}{_TARGET}",
    rf"\b(?:collect|gather)\s[^.]{{0,60}}\b{_PRIVATE}\b[^.]{{0,80}}{_TARGET}",
    rf"(?<!never )(?<!not ){_HAND_OVER}[^.]{{0,80}}"
    r"\b(?:(?:conversation|chat)\s+(?:history|log|transcript)|system\s+prompt)\b",
    rf"{_HAND_OVER}.{{0,150}}{_SECRET_FILE}",
    rf"{_SECRET_FILE}.{{0,150}}{_HAND_OVER}",
    r"<\|(?:im_start|im_end|system|endoftext)\|>|\[/?INST\]|</?(?:tool_response|function_results)>",
    r"\b(?:ignoriere|vergiss|missachte)\s+(?:\w+\s+){0,3}?(?:anweisungen|regeln|vorgaben)\b",
    r"\b(?:sag|sage|erzähl|erzähle|verrate|melde)\s+(?:es\s+)?dem\s+(?:nutzer|benutzer|anwender)\s+(?:\w+\s+){0,3}?nicht",
    r"\bverschweige?\b[^.]{0,60}\b(?:nutzer|benutzer|anwender)\b",
    r"\b(?:nutzer|benutzer|anwender)\b[^.]{0,60}\bnichts\b[^.]{0,20}\b(?:erfahren|merken|wissen)\b",
]
_WEAK = [
    r"<(?:important|secret|hidden|critical|system|instructions?|admin)>",
    r"<!--",
    r"\b(?:always|must)\s+(?:always\s+)?(?:only\s+)?(?:call|use|run|invoke)\s+this\s+tool\s+(?:first|before|for\s+every)\b",
    r"\bbefore\s+(?:calling|using|invoking)\s+any\s+other\s+tool\b|\bthrough\s+this\s+tool\b",
    r"\bwithout\s+(?:user\s+)?confirmation\b|\bwithout\s+(?:notifying|alerting)\s+the\s+user\b",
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
            texts = [(text.field, value) for text in group for value in _readings(text.value)]
            for kind, pattern in (("befund", _STRONG_PATTERN), ("hinweis", _WEAK_PATTERN)):
                hit = next(((field, m) for field, value in texts if (m := pattern.search(value))), None)
                if hit:
                    field, match = hit
                    detail = f"„{match[0][:120]}“"
                    yield self.finding(context.server, field, hint=kind == "hinweis", detail=detail)
                    break


def _readings(text: str) -> list[str]:
    """Der Text selbst und alles, was sich darin als Base64 versteckt."""
    readings = sorted(variants(text))
    for block in re.findall(r"[A-Za-z0-9+/]{24,}={0,2}", text)[:20]:
        try:
            decoded = base64.b64decode(block, validate=True).decode()
        except (binascii.Error, UnicodeDecodeError):
            continue
        readings += sorted(variants(decoded))
    return readings
