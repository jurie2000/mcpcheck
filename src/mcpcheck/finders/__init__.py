"""Finder lesen die Konfiguration je eines Programms. Neue Programme kommen in `_FINDERS` dazu."""

from pathlib import Path

from mcpcheck.finders import claude_code, claude_desktop
from mcpcheck.models import Discovery

_FINDERS = (claude_code.find, claude_desktop.find)


def find_all(home: Path, project: Path) -> Discovery:
    found = Discovery()
    for find in _FINDERS:
        find(home, project, found)
    return found
