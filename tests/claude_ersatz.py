"""Ersatz für das Programm `claude`. Merkt sich jeden Aufruf und antwortet wie vorgegeben."""

import json
from pathlib import Path
from typing import Any

FAKE = """#!{python}
import json, os, sys
folder = {folder!r}
settings = json.load(open(folder + "/settings.json"))
if sys.argv[1:3] == ["auth", "status"]:
    print(json.dumps(settings["auth"]))
    raise SystemExit(0 if settings["auth"]["loggedIn"] else 1)
text = sys.stdin.read()
number = len([name for name in os.listdir(folder) if name.startswith("call")])
call = {{"args": sys.argv[1:], "env": dict(os.environ), "cwd": os.getcwd(), "files": os.listdir("."), "stdin": text}}
json.dump(call, open(folder + f"/call{{number}}.json", "w"))
if settings.get("raw") is not None:
    print(settings["raw"])
    raise SystemExit(0)
answer = {{"is_error": False, "usage": {{"input_tokens": 100, "cache_read_input_tokens": 20, "output_tokens": 30}},
    "modelUsage": {{"claude-test-1": {{}}}}, "structured_output": {{"urteile": settings["verdicts"]}}}}
answer.update(settings.get("extra", {{}}))
print(json.dumps(answer))
"""


class Fake:
    def __init__(self, folder: Path) -> None:
        self.folder = folder
        self.settings: dict[str, Any] = {
            "auth": {"loggedIn": True, "authMethod": "claude.ai", "apiProvider": "firstParty"},
            "verdicts": [],
        }
        self.save()

    def save(self, **changes: Any) -> None:
        self.settings.update(changes)
        (self.folder / "settings.json").write_text(json.dumps(self.settings), encoding="utf-8")

    @property
    def calls(self) -> list[dict[str, Any]]:
        return [json.loads(path.read_text(encoding="utf-8")) for path in sorted(self.folder.glob("call*.json"))]
