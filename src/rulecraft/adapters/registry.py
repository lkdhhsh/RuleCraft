"""Registry of the built-in tool adapters."""

from __future__ import annotations

from rulecraft.adapters.antigravity import AntigravityAdapter
from rulecraft.adapters.base import ToolAdapter
from rulecraft.adapters.claude import ClaudeAdapter
from rulecraft.adapters.codex import CodexAdapter
from rulecraft.adapters.cursor import CursorAdapter


class AdapterRegistry:
    """Expose built-in adapters by their stable target name."""

    def __init__(self) -> None:
        self._adapters: dict[str, ToolAdapter] = {
            adapter.name: adapter
            for adapter in (
                CursorAdapter(),
                ClaudeAdapter(),
                CodexAdapter(),
                AntigravityAdapter(),
            )
        }

    def all(self) -> tuple[ToolAdapter, ...]:
        return tuple(self._adapters.values())

    def get(self, name: str) -> ToolAdapter | None:
        return self._adapters.get(name)
