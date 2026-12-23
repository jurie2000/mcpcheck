"""Alle Prüfregeln. Eine neue Regel braucht eine Klasse und einen Eintrag in `RULES`."""

from mcpcheck.rules.access import BroadAccess
from mcpcheck.rules.base import Rule
from mcpcheck.rules.remote_code import RemoteCode
from mcpcheck.rules.secrets import PlaintextSecret
from mcpcheck.rules.transport import UnencryptedTransport
from mcpcheck.rules.versions import UnpinnedVersion

RULES: tuple[Rule, ...] = (
    PlaintextSecret(),
    UnpinnedVersion(),
    BroadAccess(),
    UnencryptedTransport(),
    RemoteCode(),
)
