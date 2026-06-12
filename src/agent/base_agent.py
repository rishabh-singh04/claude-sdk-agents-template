"""
BaseAgent — thin wrapper over the Orchestrator.

Subclasses only need to supply a system prompt and a task builder.
All routing, memory, and streaming are handled by the Orchestrator.
"""

from typing import Optional

from src.core.orchestrator import Orchestrator
from src.memory.manager import MemoryManager


class BaseAgent:
    """Abstract base for all agents."""

    def __init__(self, system_prompt: str, memory: Optional[MemoryManager] = None):
        self.orchestrator = Orchestrator(
            system_prompt=system_prompt,
            memory=memory,
        )

    async def run(self, prompt: str, cwd: str = ".") -> dict:
        """Run a single agent turn and return the result dict."""
        return await self.orchestrator.run_turn(prompt, cwd=cwd)