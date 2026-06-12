from typing import List, Dict, Any
from src.core.config import config

class Conversation:
    def __init__(self, token_budget: int = 4000):
        self.token_budget = token_budget
        self.history: List[Dict[str, Any]] = []

    def add_message(self, role: str, content: Any):
        self.history.append({
            "role": role,
            "content": content
        })

    def get_budgeted_messages(self, system_prompt: str, current_user_msg: str) -> List[Dict[str, Any]]:
        """
        Assemble messages list ensuring the history matches the token budget.
        Always keeps the system prompt and the current user turn.
        """
        # Calculate tokens for system prompt and current user message first
        reserved_tokens = self._estimate_tokens(system_prompt) + self._estimate_tokens(current_user_msg)
        available_budget = self.token_budget - reserved_tokens

        # We construct messages list from history
        valid_history = []
        current_tokens = 0

        # Traverse history backwards to keep the most recent messages
        for msg in reversed(self.history):
            msg_tokens = self._estimate_msg_tokens(msg)
            if current_tokens + msg_tokens <= available_budget:
                valid_history.insert(0, msg)
                current_tokens += msg_tokens
            else:
                # Budget exceeded, drop older message
                break

        return valid_history

    def _estimate_tokens(self, text: str) -> int:
        # KISS: Estimation based on character count / 4
        return max(1, len(text) // 4)

    def _estimate_msg_tokens(self, msg: Dict[str, Any]) -> int:
        content = msg.get("content")
        if isinstance(content, str):
            return self._estimate_tokens(content)
        elif isinstance(content, list):
            # Handles block list content (text or tool_use)
            total = 0
            for part in content:
                if isinstance(part, dict):
                    if "text" in part:
                        total += self._estimate_tokens(part["text"])
                    elif "input" in part:
                        total += self._estimate_tokens(str(part["input"]))
            return total
        return 0
