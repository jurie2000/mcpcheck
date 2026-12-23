"""Variablen in Konfigurationswerten, wie Claude Code sie versteht: `${NAME}` und `${NAME:-Standardwert}`."""

import re

_VARIABLE = re.compile(r"\$\{[^}:]+(?::-([^}]*))?\}")


def literal(text: str) -> str:
    """Lässt nur übrig, was wirklich in der Datei steht: Variablen fallen weg, Standardwerte bleiben."""
    return _VARIABLE.sub(lambda match: match[1] or "", text)
