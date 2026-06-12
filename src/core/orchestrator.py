"""
Orchestrator — the brain.

Routes user turns to the Claude Agent SDK, manages tool dispatches,
streams output, and updates memory after each turn.
"""

import sys
from pathlib import Path
from typing import Optional

from claude_agent_sdk import ClaudeAgentOptions, query

from src.core.config import config
from src.core.conversation import Conversation
from src.memory.manager import MemoryManager


def _load_system_prompt(path: Optional[str] = None) -> str:
    """Load the active system prompt from the file specified in config."""
    prompt_path = Path(path or config.SYSTEM_PROMPT_FILE)
    if prompt_path.exists():
        return prompt_path.read_text(encoding="utf-8").strip()
    # Fallback inline prompt
    return (
        "You are an expert Python test engineer. "
        "Write pytest tests, run them, fix failures until all pass."
    )


class Orchestrator:
    """
    Receives a user task, assembles context, calls Claude Agent SDK,
    streams the response, and stores results in memory.
    """

    def __init__(self, system_prompt: Optional[str] = None, memory: Optional[MemoryManager] = None):
        self.system_prompt = system_prompt or _load_system_prompt()
        self.memory = memory or MemoryManager()
        self.conversation = Conversation(token_budget=config.HISTORY_TOKEN_BUDGET)

    async def run_turn(self, user_message: str, cwd: str = ".") -> dict:
        """
        Execute one full agent turn:
        1. Fetch memory context
        2. Assemble prompt
        3. Call Claude Agent SDK with streaming + tools
        4. Stream tokens to stdout
        5. Store results in memory
        6. Return structured result
        """
        # 1 — Memory context
        memory_context = self.memory.get_context_for_turn()

        # 2 — Build the full prompt fed to the SDK
        #     The SDK manages its own tool loop, so we only need the task prompt.
        prompt_parts = []
        if memory_context:
            prompt_parts.append(f"<context>\n{memory_context}\n</context>\n")
        prompt_parts.append(user_message)
        full_prompt = "\n".join(prompt_parts)

        # Record user message in conversation history
        self.conversation.add_message("user", user_message)

        # 3 — Call Claude Agent SDK
        messages = []
        print(f"\n▶ Agent working on task ...\n", flush=True)

        async for message in query(
            prompt=full_prompt,
            options=ClaudeAgentOptions(
                system_prompt=self.system_prompt,
                allowed_tools=["Read", "Write", "Edit", "Bash", "Glob"],
                cwd=cwd,
            ),
        ):
            msg_str = str(message)
            messages.append(msg_str)

            # 4 — Stream output
            if config.STREAM_ENABLED:
                # Print each chunk from the SDK
                print(f"  → {msg_str}", flush=True)

        # 5 — Store in memory
        assistant_text = "\n".join(messages[-3:]) if messages else ""
        self.conversation.add_message("assistant", assistant_text)
        self.memory.store_session_fact(f"Processed task: {user_message[:80]}")

        # 6 — Return structured result
        return {
            "messages": messages,
            "message_count": len(messages),
        }

    def update_system_prompt(self, new_prompt: str):
        """Swap the system prompt (used by the Optimizer)."""
        self.system_prompt = new_prompt

    def reset(self):
        """Clear all ephemeral state for a fresh run."""
        self.memory.clear_task()
        self.conversation = Conversation(token_budget=config.HISTORY_TOKEN_BUDGET)
