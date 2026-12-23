"""Merkt sich, welche Werkzeugdefinitionen der Nutzer freigegeben hat."""

import hashlib
import json
import os
import tempfile
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, Field, ValidationError

from mcpcheck.models import ServerConfig, ToolSnapshot


class ApprovalError(RuntimeError):
    """Die Freigabedatei ist nicht lesbar."""


class Approval(BaseModel):
    """Fingerabdrücke eines Servers: Werkzeugname zu SHA-256 der Definition."""

    tools: dict[str, str]
    instructions: str


class _File(BaseModel):
    version: Literal[1]
    servers: dict[str, Approval] = Field(default_factory=dict)


def fingerprint(snapshot: ToolSnapshot) -> Approval:
    digests: dict[str, list[str]] = {}
    for tool in snapshot.tools:
        definition = {key: value for key, value in tool.items() if key != "_meta"}
        digests.setdefault(str(tool.get("name")), []).append(_digest(definition))
    # Gleiche Namen werden zusammengefasst, damit sich keine Definition hinter einer anderen versteckt.
    tools = {name: found[0] if len(found) == 1 else _digest(sorted(found)) for name, found in sorted(digests.items())}
    return Approval(tools=tools, instructions=_digest(snapshot.instructions or ""))


def _digest(value: Any) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


class ApprovalStore:
    def __init__(self, path: Path) -> None:
        self.path = path

    def get(self, server: ServerConfig) -> Approval | None:
        return self._load().servers.get(_key(server))

    def put(self, server: ServerConfig, approval: Approval) -> None:
        data = self._load()
        data.servers[_key(server)] = approval
        self.path.parent.mkdir(parents=True, exist_ok=True)
        # Erst vollständig schreiben, dann austauschen. mkstemp legt die Datei nur für den Nutzer lesbar an.
        handle, temporary = tempfile.mkstemp(dir=self.path.parent)
        with os.fdopen(handle, "w", encoding="utf-8") as file:
            file.write(data.model_dump_json(indent=2))
        os.replace(temporary, self.path)

    def _load(self) -> _File:
        try:
            return _File.model_validate_json(self.path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            return _File(version=1)
        except (OSError, ValidationError, UnicodeDecodeError) as error:
            raise ApprovalError(f"{self.path} ist nicht lesbar") from error


def _key(server: ServerConfig) -> str:
    return f"{server.id}@{server.project or ''}"
