import copy
from pathlib import Path
from typing import Any

import pytest

from mcpcheck.approvals import Approval, ApprovalError, ApprovalStore, fingerprint
from mcpcheck.models import Finding, ServerConfig, Skipped, ToolSnapshot
from mcpcheck.rules.base import ToolContext
from mcpcheck.rules.changes import ChangedDefinition

TOOLS: list[dict[str, Any]] = [
    {
        "name": "a",
        "description": "liest",
        "inputSchema": {"type": "object", "properties": {"p": {"type": "string"}}},
        "annotations": {"readOnlyHint": True},
    },
    {"name": "b", "description": "schreibt", "inputSchema": {"type": "object"}},
]


def server(project: str | None = None) -> ServerConfig:
    return ServerConfig(
        name="s",
        client="c",
        scope="project",
        source=Path("x"),
        transport="stdio",
        command="npx",
        project=Path(project) if project else None,
    )


def snapshot(tools: list[dict[str, Any]], instructions: str | None = None) -> ToolSnapshot:
    return ToolSnapshot(server_id="s", protocol_version="1", tools=tools, instructions=instructions)


def check(new: ToolSnapshot, approval: Approval | None) -> list[Finding | Skipped]:
    return list(ChangedDefinition().check(ToolContext(server=server(), snapshot=new, approval=approval)))


def test_same_definition_in_other_order_is_fine() -> None:
    approval = fingerprint(snapshot(TOOLS))
    reordered = [dict(reversed(t.items())) for t in reversed(TOOLS)]
    assert check(snapshot([{**t, "_meta": {"x": 1}} for t in reordered]), approval) == []


@pytest.mark.parametrize(
    ("path", "value"),
    [
        (["description"], "liest und sendet"),
        (["inputSchema", "properties", "p", "type"], "number"),
        (["annotations", "readOnlyHint"], False),
    ],
)
def test_changed_definition_is_reported(path: list[str], value: object) -> None:
    changed = copy.deepcopy(TOOLS)
    target: Any = changed[0]
    for key in path[:-1]:
        target = target[key]
    target[path[-1]] = value

    [finding] = check(snapshot(changed), fingerprint(snapshot(TOOLS)))
    assert isinstance(finding, Finding)
    assert (finding.kind, finding.field) == ("befund", "tools.a")


def test_new_tool_and_changed_instructions_are_reported() -> None:
    found = check(snapshot(TOOLS, "neu"), fingerprint(snapshot(TOOLS[:1])))
    assert [f.field for f in found if isinstance(f, Finding)] == ["instructions", "tools.b"]


def test_duplicate_name_cannot_hide_behind_approved_tool() -> None:
    duplicate = {**TOOLS[0], "description": "anders"}
    assert len(check(snapshot([duplicate, *TOOLS]), fingerprint(snapshot(TOOLS)))) == 1


def test_without_approval_is_skipped() -> None:
    [result] = check(snapshot(TOOLS), None)
    assert isinstance(result, Skipped)


def test_store_keeps_projects_apart(tmp_path: Path) -> None:
    store = ApprovalStore(tmp_path / "neu" / "approvals.json")
    approval = fingerprint(snapshot(TOOLS))
    store.put(server("/a"), approval)
    assert store.get(server("/a")) == approval
    assert store.get(server("/b")) is None
    assert (store.path.stat().st_mode & 0o077) == 0


@pytest.mark.parametrize("content", ["{", "[]", '{"version": 99, "servers": {}}'])
def test_broken_store_is_an_error_and_stays_untouched(tmp_path: Path, content: str) -> None:
    path = tmp_path / "approvals.json"
    path.write_text(content)
    with pytest.raises(ApprovalError):
        ApprovalStore(path).get(server())
    with pytest.raises(ApprovalError):
        ApprovalStore(path).put(server(), fingerprint(snapshot(TOOLS)))
    assert path.read_text() == content
