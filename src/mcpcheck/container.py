"""Startet einen fremden MCP-Server in Docker.

Zwei getrennte Schritte: Das Paket wird mit Netz in ein leeres Volume installiert.
Danach läuft der Server ohne Netz, ohne Dateien des Nutzers und mit Platzhaltern statt echter Schlüssel.
"""

import os
import shlex
import subprocess
import uuid
from dataclasses import dataclass
from types import TracebackType
from typing import Self

from mcpcheck.launcher import Launch
from mcpcheck.models import ServerConfig

PLACEHOLDER = "mcpcheck-platzhalter"
_IMAGES = {"python": "python:3.12-slim", "node": "node:24-slim"}
_INSTALL = {
    "python": 'python -m venv /opt/app && /opt/app/bin/pip install --quiet --no-cache-dir -- "$@"',
    "node": 'npm install --prefix /opt/app --no-audit --no-fund --loglevel=error -- "$1"',
}
_LIMITS = ["--cap-drop", "ALL", "--security-opt", "no-new-privileges", "--memory", "1g", "--pids-limit", "256"]


class SandboxError(RuntimeError):
    """Docker fehlt oder die Installation ist gescheitert."""


@dataclass(frozen=True)
class SandboxSettings:
    install_timeout: float = 300
    start_timeout: float = 60
    install_docker_args: tuple[str, ...] = ()

    @classmethod
    def from_env(cls, start_timeout: float = 60) -> Self:
        """MCPCHECK_INSTALL_DOCKER_ARGS ergänzt nur den Installationsschritt, etwa für einen Firmen-Proxy."""
        extra = shlex.split(os.environ.get("MCPCHECK_INSTALL_DOCKER_ARGS", ""))
        return cls(start_timeout=start_timeout, install_docker_args=tuple(extra))


class Sandbox:
    def __init__(self, server: ServerConfig, launch: Launch, settings: SandboxSettings) -> None:
        self._server = server
        self._launch = launch
        self._settings = settings
        self._name = f"mcpcheck-{uuid.uuid4().hex[:12]}"

    def install_command(self) -> list[str]:
        return [
            *["docker", "run", "--rm", "--name", self._name, *_LIMITS],
            *["-v", f"{self._name}:/opt/app", *self._settings.install_docker_args],
            *[_IMAGES[self._launch.ecosystem], "sh", "-c", _INSTALL[self._launch.ecosystem]],
            *["sh", self._launch.package, *self._launch.extra_packages],
        ]

    def run_command(self) -> list[str]:
        env = [part for key in self._server.env for part in ("-e", f"{key}={PLACEHOLDER}")]
        if self._launch.ecosystem == "python":
            folder, program = "/tmp", [f"/opt/app/bin/{self._launch.executable}"]
        else:
            # npx findet das installierte Paket nur in dessen Ordner.
            folder, program = "/opt/app", ["npx", "--no", "--offline", "--", self._launch.executable]
        return [
            *["docker", "run", "--rm", "-i", "--init", "--name", self._name, *_LIMITS],
            *["--network", "none", "--read-only", "--tmpfs", "/tmp", "--user", "65534:65534"],
            *["-v", f"{self._name}:/opt/app:ro", "-w", folder, *env, "-e", "HOME=/tmp"],
            *[_IMAGES[self._launch.ecosystem], *program, *self._launch.args],
        ]

    def __enter__(self) -> Self:
        try:
            result = subprocess.run(
                self.install_command(),
                stdin=subprocess.DEVNULL,
                capture_output=True,
                text=True,
                errors="replace",
                timeout=self._settings.install_timeout,
            )
        except FileNotFoundError:
            raise SandboxError("Docker ist nicht installiert") from None
        except subprocess.TimeoutExpired:
            self._remove()
            raise SandboxError("Installation hat das Zeitlimit überschritten") from None
        except BaseException:
            self._remove()
            raise
        if result.returncode != 0:
            self._remove()
            detail = (result.stderr.strip().splitlines() or ["keine Meldung"])[-1]
            raise SandboxError(f"Installation fehlgeschlagen: {detail}")
        return self

    def __exit__(
        self, kind: type[BaseException] | None, error: BaseException | None, trace: TracebackType | None
    ) -> None:
        self._remove()

    def _remove(self) -> None:
        for command in (["rm", "-f"], ["volume", "rm", "-f"]):
            subprocess.run(["docker", *command, self._name], capture_output=True, check=False)
