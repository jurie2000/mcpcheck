"""Claude Desktop: claude_desktop_config.json.

Quelle: https://modelcontextprotocol.io/docs/develop/connect-local-servers
"""

from pathlib import Path

from mcpcheck.finders.base import add_servers, load_json
from mcpcheck.models import Discovery

_FOLDERS = ("Library/Application Support/Claude", "AppData/Roaming/Claude", ".config/Claude")


def find(home: Path, project: Path, found: Discovery) -> None:
    for folder in _FOLDERS:
        path = home / folder / "claude_desktop_config.json"
        servers = load_json(path, found).get("mcpServers")
        add_servers(servers, client="claude-desktop", scope="user", source=path, found=found)
