"""Gemeinsame Datenmodelle."""

from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, Field

Transport = Literal["stdio", "http", "sse", "ws"]


class ServerConfig(BaseModel):
    """Ein Eintrag aus einer Konfigurationsdatei, unverändert übernommen.

    `args`, `env`, `url` und `headers` können Geheimnisse enthalten und dürfen nicht ungeschwärzt ausgegeben werden.
    """

    name: str
    client: str
    scope: str
    source: Path
    transport: Transport
    command: str | None = None
    args: list[str] = Field(default_factory=list, repr=False)
    env: dict[str, str] = Field(default_factory=dict, repr=False)
    url: str | None = Field(default=None, repr=False)
    headers: dict[str, str] = Field(default_factory=dict, repr=False)
    project: Path | None = None

    @property
    def id(self) -> str:
        return f"{self.client}:{self.scope}:{self.name}"


class Problem(BaseModel):
    source: Path
    message: str


class Discovery(BaseModel):
    servers: list[ServerConfig] = Field(default_factory=list)
    problems: list[Problem] = Field(default_factory=list)


class ToolSnapshot(BaseModel):
    """Was ein Server über sich und seine Werkzeuge sagt. Alle Texte sind nicht vertrauenswürdig."""

    server_id: str
    protocol_version: str
    server_name: str | None = None
    server_version: str | None = None
    instructions: str | None = None
    tools: list[dict[str, Any]] = Field(default_factory=list)


class Finding(BaseModel):
    """Ein Ergebnis einer Regel. Nennt nur die Fundstelle, nie den gefundenen Wert."""

    rule: str
    kind: Literal["befund", "hinweis"] = "befund"
    title: str
    server_id: str
    source: Path
    field: str
    reason: str
    fix: str
    detail: str = ""


class Skipped(BaseModel):
    """Eine Regel konnte diesen Server nicht beurteilen."""

    rule: str
    server_id: str
    reason: str


class ComparedText(BaseModel):
    """Was mcpcheck und der Cisco-Scanner zu demselben Text melden. Leere Listen heißen: nichts."""

    server_id: str
    field: str
    mcpcheck: list[str]
    cisco: list[str]


class Report(BaseModel):
    servers: list[str]
    findings: list[Finding]
    skipped: list[Skipped]
    problems: list[Problem]
    tools_checked: list[str]
    tools_not_checked: list[str]
    incomplete: bool
    comparison: list[ComparedText] = Field(default_factory=list)
