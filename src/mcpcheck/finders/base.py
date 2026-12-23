"""Hilfen, die alle Finder teilen."""

import json
from pathlib import Path
from typing import Any

from pydantic import ValidationError

from mcpcheck.models import Discovery, Problem, ServerConfig

_TRANSPORTS = {"stdio": "stdio", "http": "http", "streamable-http": "http", "sse": "sse", "ws": "ws"}


def load_json(path: Path, found: Discovery) -> dict[str, Any]:
    """Liest ein JSON-Objekt. Fehlt die Datei, ist das kein Problem."""
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except FileNotFoundError:
        return {}
    except (OSError, ValueError, RecursionError) as error:
        found.problems.append(Problem(source=path, message=f"nicht lesbar ({type(error).__name__})"))
        return {}
    if not isinstance(data, dict):
        found.problems.append(Problem(source=path, message="enthält kein JSON-Objekt"))
        return {}
    return data


def add_servers(
    entries: Any, *, client: str, scope: str, source: Path, found: Discovery, project: Path | None = None
) -> None:
    """Übernimmt einen `mcpServers`-Block. Meldungen nennen nie Werte, weil die geheim sein können."""
    if entries is None:
        return
    if not isinstance(entries, dict):
        found.problems.append(Problem(source=source, message="mcpServers ist kein Objekt"))
        return
    for name, entry in entries.items():
        try:
            found.servers.append(_parse(name, entry, client, scope, source, project))
        except ValidationError as error:
            fields = ", ".join(sorted({str(e["loc"][0]) for e in error.errors() if e["loc"]}))
            found.problems.append(Problem(source=source, message=f"Server {name!r}: ungültiges Feld {fields}"))
        except ValueError as error:
            found.problems.append(Problem(source=source, message=f"Server {name!r}: {error}"))


def _parse(name: str, entry: Any, client: str, scope: str, source: Path, project: Path | None) -> ServerConfig:
    if not isinstance(entry, dict):
        raise ValueError("Eintrag ist kein Objekt")
    kind = entry.get("type") or ("stdio" if "command" in entry else "http")
    transport = _TRANSPORTS.get(kind) if isinstance(kind, str) else None
    if transport is None:
        raise ValueError("unbekannter Typ")
    if not entry.get("command" if transport == "stdio" else "url"):
        raise ValueError("weder Startbefehl noch passende Adresse angegeben")
    known = {key: entry[key] for key in ("command", "args", "env", "url", "headers") if entry.get(key) is not None}
    return ServerConfig.model_validate(
        {
            **known,
            "name": name,
            "client": client,
            "scope": scope,
            "source": source,
            "transport": transport,
            "project": project,
        }
    )
