"""
Orchestrator — the central routing brain.

Responsibilities
----------------
1. Assemble the full prompt (memory context + user message).
2. Call the Claude Agent SDK with streaming and tool support.
3. Retry up to ``MAX_AGENT_RETRIES`` times on transient failures.
4. Stream output tokens to stdout (when STREAM_ENABLED).
5. Persist results and session facts in memory after each turn.
6. Return a structured result dict to the caller.
"""

import asyncio
import sys
from pathlib import Path
from typing import Optional

from claude_agent_sdk import ClaudeAgentOptions, query

from src.core.config import config
from src.core.conversation import Conversation
from src.memory.manager import MemoryManager
from src.utils.logger import logger


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _load_system_prompt(path: Optional[str] = None) -> str:
    """Load the active system prompt from *path* (defaults to config value)."""
    prompt_path = Path(path or config.SYSTEM_PROMPT_FILE)
    if prompt_path.exists():
        return prompt_path.read_text(encoding="utf-8").strip()
    # Inline fallback — should never be hit when prompts/test_writer.md is present.
    return (
        "You are an expert Python test engineer. "
        "Write pytest tests, run them, and fix failures until all tests pass."
    )


# ---------------------------------------------------------------------------
# Orchestrator
# ---------------------------------------------------------------------------

class Orchestrator:
    """
    Receives a user task, assembles context, calls the Claude Agent SDK,
    streams the response, and stores results in memory.

    Parameters
    ----------
    system_prompt:
        Override the system prompt for this instance.
    memory:
        Shared ``MemoryManager``; a private one is created if not supplied.
    """

    def __init__(
        self,
        system_prompt: Optional[str] = None,
        memory: Optional[MemoryManager] = None,
    ) -> None:
        self.system_prompt: str = system_prompt or _load_system_prompt()
        self.memory: MemoryManager = memory or MemoryManager()
        self.conversation: Conversation = Conversation(
            token_budget=config.HISTORY_TOKEN_BUDGET
        )

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    async def run_turn(self, user_message: str, cwd: str = ".") -> dict:
        """
        Execute one full agent turn.

        Steps
        -----
        1. Fetch memory context.
        2. Assemble the full prompt.
        3. Call the Claude Agent SDK (with retry on transient errors).
        4. Stream output tokens to stdout.
        5. Persist results in memory.
        6. Return a structured result dict.

        The returned dict always contains:

        * ``messages``       — list of raw SDK message strings.
        * ``message_count``  — ``len(messages)``.
        * ``success``        — ``True`` if the SDK call succeeded.
        * ``error``          — error string on failure, else ``None``.
        * ``attempts``       — number of SDK call attempts made.
        """
        # 1 — Memory context
        memory_context = self.memory.get_context_for_turn()

        # 2 — Build the full prompt
        prompt_parts: list[str] = []
        if memory_context:
            prompt_parts.append(f"<context>\n{memory_context}\n</context>\n")
        prompt_parts.append(user_message)
        full_prompt = "\n".join(prompt_parts)

        self.conversation.add_message("user", user_message)

        # 3 — Call SDK with retry
        messages, error, attempts = await self._call_sdk_with_retry(full_prompt, cwd)

        # 4 — Stream (already done inside _call_sdk_with_retry)
        #    Nothing extra needed here.

        # 5 — Store results in memory
        if messages:
            # Keep only the most informative tail to avoid flooding the prompt.
            assistant_text = "\n".join(messages[-5:])
            self.conversation.add_message("assistant", assistant_text)
        self.memory.store_session_fact(f"Processed task: {user_message[:80]}")

        # 6 — Structured result
        return {
            "messages": messages,
            "message_count": len(messages),
            "success": error is None,
            "error": error,
            "attempts": attempts,
        }

    def update_system_prompt(self, new_prompt: str) -> None:
        """Swap the system prompt (used by the Optimizer)."""
        self.system_prompt = new_prompt

    def reset(self) -> None:
        """Clear all ephemeral state for a fresh run."""
        self.memory.clear_task()
        self.conversation = Conversation(token_budget=config.HISTORY_TOKEN_BUDGET)

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    async def _call_sdk_with_retry(
        self, full_prompt: str, cwd: str
    ) -> tuple[list[str], Optional[str], int]:
        """
        Call the Claude Agent SDK, retrying up to ``MAX_AGENT_RETRIES`` times
        on transient failures (network errors, timeouts, etc.).

        Returns
        -------
        messages : list[str]
            All raw SDK message strings collected during the successful call.
        error : str or None
            Human-readable error description on final failure, else ``None``.
        attempts : int
            Total number of call attempts (1 on first-try success).
        """
        max_attempts = max(1, config.MAX_AGENT_RETRIES)
        last_error: Optional[str] = None

        for attempt in range(1, max_attempts + 1):
            if attempt == 1:
                logger.info("▶ Agent working on task …")
            else:
                wait = 2 ** (attempt - 1)  # exponential back-off: 2s, 4s, …
                logger.warning(
                    f"  ⟳ Retry {attempt - 1}/{max_attempts - 1} "
                    f"(waiting {wait}s after error: {last_error})"
                )
                await asyncio.sleep(wait)

            messages: list[str] = []
            try:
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

                    if config.STREAM_ENABLED:
                        print(f"  → {msg_str}", flush=True)

                # Successful call — return immediately.
                return messages, None, attempt

            except Exception as exc:
                last_error = f"{type(exc).__name__}: {exc}"
                logger.error(f"  ✗ SDK call failed (attempt {attempt}): {last_error}")

        # All attempts exhausted.
        logger.error(f"  ✗ All {max_attempts} attempts failed.  Last error: {last_error}")
        return [], last_error, max_attempts
