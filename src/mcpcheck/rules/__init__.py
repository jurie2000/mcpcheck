"""Alle Prüfregeln. Eine neue Regel braucht eine Klasse und einen Eintrag in `RULES` oder `TOOL_RULES`."""

from mcpcheck.rules.access import BroadAccess
from mcpcheck.rules.base import Rule, ToolRule
from mcpcheck.rules.changes import ChangedDefinition
from mcpcheck.rules.combination import RiskyCombination
from mcpcheck.rules.hidden_characters import HiddenCharacters
from mcpcheck.rules.instructions import HiddenInstructions
from mcpcheck.rules.remote_code import RemoteCode
from mcpcheck.rules.secrets import PlaintextSecret
from mcpcheck.rules.shadowing import Shadowing
from mcpcheck.rules.transport import UnencryptedTransport
from mcpcheck.rules.versions import UnpinnedVersion

RULES: tuple[Rule, ...] = (
    PlaintextSecret(),
    UnpinnedVersion(),
    BroadAccess(),
    UnencryptedTransport(),
    RemoteCode(),
)
TOOL_RULES: tuple[ToolRule, ...] = (
    HiddenCharacters(),
    HiddenInstructions(),
    Shadowing(),
    ChangedDefinition(),
    RiskyCombination(),
)
