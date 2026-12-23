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


def normalize(text: str) -> str:
    """Vereinheitlicht Schreibweisen, damit Suchmuster nicht an unsichtbaren Zeichen oder Umbrüchen scheitern."""
    visible = "".join(c for c in unicodedata.normalize("NFKC", text) if unicodedata.category(c) != "Cf")
    return re.sub(r"\s+", " ", visible)
