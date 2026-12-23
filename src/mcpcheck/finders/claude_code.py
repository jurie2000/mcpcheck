"""Claude Code: .mcp.json im Projekt und ~/.claude.json.

Quelle: https://code.claude.com/docs/en/mcp
"""

from pathlib import Path

from mcpcheck.finders.base import add_servers, load_json
from mcpcheck.models import Discovery

CLIENT = "claude-code"


def find(home: Path, project: Path, found: Discovery) -> None:
    project = project.resolve()
    shared = project / ".mcp.json"
    add_servers(
        load_json(shared, found).get("mcpServers"),
        client=CLIENT,
        scope="project",
        source=shared,
        found=found,
        project=project,
    )

    personal = home / ".claude.json"
    data = load_json(personal, found)
    projects = data.get("projects")
    local = projects.get(str(project)) if isinstance(projects, dict) else None
    if isinstance(local, dict):
        add_servers(
            local.get("mcpServers"), client=CLIENT, scope="local", source=personal, found=found, project=project
        )
    add_servers(data.get("mcpServers"), client=CLIENT, scope="user", source=personal, found=found)
