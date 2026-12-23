"""R06: Unsichtbare oder irreführende Zeichen."""

import re
import unicodedata
from collections.abc import Iterator

from mcpcheck.models import Finding, Skipped
from mcpcheck.rules.base import ToolContext, ToolRule
from mcpcheck.texts import BLANKS, LOOKALIKES, Text, grouped_texts

_FLAG = re.compile("\U0001f3f4[\U000e0020-\U000e007e]{1,8}\U000e007f")
_SELECTORS = re.compile("[\ufe00-\ufe0f]{2,}|[\U000e0100-\U000e01ef]{2,}")
_PUSHED_AWAY = re.compile(r"[^\S\n]{100}|\n(?:[ \t\r]*\n){29}")
_JOINERS = "\u200c\u200d"
_DIRECTION_MARKS = "\u200e\u200f\u061c"


class HiddenCharacters(ToolRule):
    id = "R06"
    title = "Versteckte oder irreführende Zeichen"
    reason = "Das Modell liest diese Zeichen mit, du siehst sie in der Anzeige aber nicht oder falsch."
    fix = "Server nicht benutzen, bis der Anbieter die Zeichen erklärt oder entfernt hat."

    def check(self, context: ToolContext) -> Iterator[Finding | Skipped]:
        for texts in grouped_texts(context.snapshot):
            for text in texts:
                problem = _find(text)
                if problem:
                    yield self.finding(context.server, text.field, detail=problem)
                    break


def _find(text: Text) -> str | None:
    value = _FLAG.sub("", text.value)
    hidden = sorted({c for i, c in enumerate(value) if _is_hidden(value, i)})
    if hidden:
        return "Zeichen " + ", ".join(f"U+{ord(c):04X}" for c in hidden[:5])
    if _SELECTORS.search(value):
        return "Folge von Variantenzeichen, kann Text verstecken"
    if _PUSHED_AWAY.search(value):
        return "langer Leerraum schiebt Text aus dem Blick"
    if text.is_name and any(unicodedata.name(c, "").startswith("FULLWIDTH LATIN") for c in value):
        return "Name enthält breite Sonderformen lateinischer Buchstaben"
    if any(_mixes_scripts(word) for word in re.findall(r"[^\W\d_]+", value) if text.is_name or len(word) > 3):
        return "Wort mischt lateinische mit ähnlich aussehenden Buchstaben"
    return None


def _is_hidden(value: str, index: int) -> bool:
    char = value[index]
    category = unicodedata.category(char)
    if char in BLANKS:
        # In koreanischem Text und in Blindenschrift kommen diese Zeichen auch regulär vor.
        script = "BRAILLE" if char == "\u2800" else "HANGUL"
        return not any(unicodedata.name(c, "").startswith(script) for c in value if c not in BLANKS)
    if category == "Cc":
        return char not in "\t\n\r"
    if category == "Co":
        return True
    if category != "Cf":
        return False
    if char in _JOINERS:
        # Nötig in Emojis und in Schriften wie Persisch oder Hindi, aber nie zwischen lateinischen Buchstaben.
        around = value[index - 1 : index] + value[index + 1 : index + 2]
        return len(around) < 2 or around[0].isascii() or around[1].isascii()
    if char in _DIRECTION_MARKS:
        return not any(unicodedata.bidirectional(c) in {"R", "AL"} for c in value)
    return unicodedata.bidirectional(char) != "AN"


def _mixes_scripts(word: str) -> bool:
    latin = any(unicodedata.name(char, "").startswith("LATIN") for char in word)
    return latin and word.translate(LOOKALIKES) != word
