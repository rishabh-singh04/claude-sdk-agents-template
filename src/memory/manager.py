from typing import Any, Optional
from src.memory.working import WorkingMemory
from src.memory.session import SessionMemory
from src.memory.cache import ToolResultCache
from src.core.config import config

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

    def store_tool_result(self, tool_name: str, raw_result: str):
        # Determine TTL based on tool type
        ttl = config.TOOL_CACHE_TTL_FILE
        if "bash" in tool_name or "pytest" in raw_result:
            ttl = config.TOOL_CACHE_TTL_BASH
        
        self.cache.set(tool_name, raw_result, ttl)

    def get_cached_tool_result(self, tool_name: str) -> Optional[str]:
        return self.cache.get(tool_name)

    def clear_task(self):
        self.working.clear()

# Global memory manager instance
memory_manager = MemoryManager()
