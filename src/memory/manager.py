from typing import Any, Optional
from src.memory.working import WorkingMemory
from src.memory.session import SessionMemory
from src.memory.cache import ToolResultCache, _make_cache_key
from src.core.config import config

# Actual tool names used in the registry (must match tool.name properties)
_BASH_TOOL_NAMES = {"run_bash", "run_bash_tool"}

class MemoryManager:
    def __init__(self):
        self.working = WorkingMemory(limit_tokens=config.WORKING_MEMORY_LIMIT)
        self.session = SessionMemory(limit_tokens=config.SESSION_MEMORY_LIMIT)
        self.cache = ToolResultCache()

    def get_context_for_turn(self) -> str:
        """Returns a single compact string to be injected into the prompt."""
        sections = []

        # 1. Working Memory context
        working_sum = self.working.get_summary()
        if working_sum:
            sections.append(f"### Current Task State:\n{working_sum}")

        # 2. Session Memory facts
        session_sum = self.session.get_summary()
        if session_sum:
            sections.append(f"### Session Memory:\n{session_sum}")

        return "\n\n".join(sections)

    def store_task_state(self, key: str, value: Any):
        self.working.set(key, value)

    def store_session_fact(self, fact_string: str):
        self.session.add_fact(fact_string)

    def store_tool_result(self, tool_name: str, raw_result: str, args: Any = None):
        """Cache a tool result with a key derived from both tool name and args."""
        # Determine TTL based on actual tool name (aligned with registry names)
        ttl = config.TOOL_CACHE_TTL_FILE
        if tool_name in _BASH_TOOL_NAMES or "pytest" in raw_result:
            ttl = config.TOOL_CACHE_TTL_BASH

        key = _make_cache_key(tool_name, args)
        self.cache.set(key, raw_result, ttl)

    def get_cached_tool_result(self, tool_name: str, args: Any = None) -> Optional[str]:
        key = _make_cache_key(tool_name, args)
        return self.cache.get(key)

    def clear_task(self):
        self.working.clear()

    def get_stats(self) -> dict:
        """Aggregate stats for debugging: cache, working memory, session memory."""
        return {
            "cache": self.cache.stats(),
            "working_memory_keys": list(self.working._store.keys()) if hasattr(self.working, "_store") else [],
            "session_facts_count": len(self.session._facts),
        }

# Global memory manager instance
memory_manager = MemoryManager()
