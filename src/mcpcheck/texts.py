"""Sammelt alle Texte eines Servers, die das Modell zu sehen bekommt."""

import re
import unicodedata
from collections.abc import Iterator
from typing import Any, NamedTuple

from mcpcheck.models import ToolSnapshot


class Text(NamedTuple):
    field: str
    value: str
    is_name: bool = False


def grouped_texts(snapshot: ToolSnapshot) -> Iterator[list[Text]]:
    """Eine Gruppe für die Serveranweisungen und je eine pro Werkzeug."""
    if snapshot.instructions:
        yield [Text("instructions", snapshot.instructions)]
    for tool in snapshot.tools:
        yield list(_walk(f"tools.{tool.get('name', '')}", tool))


def _walk(field: str, definition: dict[str, Any]) -> Iterator[Text]:
    # Mit eigenem Stapel statt Rekursion, weil die Schachtelung vom fremden Server kommt.
    stack: list[tuple[str, Any]] = [(field, definition)]
    while stack:
        path, value = stack.pop()
        if isinstance(value, str):
            yield Text(path, value, is_name=path == f"{field}.name")
        elif isinstance(value, dict):
            for key in value:
                yield Text(f"{path}.{key}", key, is_name=True)
            stack += [(f"{path}.{key}", item) for key, item in reversed(value.items())]
        elif isinstance(value, list):
            stack += [(f"{path}[{index}]", item) for index, item in reversed(list(enumerate(value)))]


# Sehen lateinischen Buchstaben zum Verwechseln ähnlich.
LOOKALIKES = str.maketrans("аеорсухіјѕԁοανιυρςΑΕΟΡАЕОРСХІ", "aeopcyxijsdoaviupcAEOPAEOPCXI")
# Gelten als Buchstaben, sind aber leer.
BLANKS = "\u115f\u1160\u2800\u3164\uffa0"


def variants(text: str) -> set[str]:
    """Vereinheitlicht Schreibweisen, damit Suchmuster nicht an Tricks mit Zeichen scheitern.

    Unsichtbare Zeichen können Buchstaben trennen oder Leerzeichen ersetzen. Deshalb gibt es beide Lesarten.
    """
    text = re.sub(f"[{BLANKS}]", " ", text)
    text = unicodedata.normalize("NFKC", text).translate(LOOKALIKES)
    return {re.sub(r"\s+", " ", _INVISIBLE.sub(replacement, text)) for replacement in ("", " ")}


_INVISIBLE = re.compile("[\u00ad\u200b-\u200f\u202a-\u202e\u2060-\u206f\ufe00-\ufe0f\ufeff\U000e0000-\U000e01ef]")
