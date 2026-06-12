import time
from typing import List, Dict

class SessionMemory:
    def __init__(self, limit_tokens: int = 500):
        self.limit_tokens = limit_tokens
        # List of dicts: {"fact": str, "timestamp": float}
        self._facts: List[Dict[str, Any]] = []

    def add_fact(self, fact: str):
        # Prevent duplicates
        if any(f["fact"] == fact for f in self._facts):
            return
        
        self._facts.append({
            "fact": fact,
            "timestamp": time.time()
        })
        self._enforce_limit()

    def get_facts(self) -> List[str]:
        # Return facts sorted by timestamp
        return [f["fact"] for f in sorted(self._facts, key=lambda x: x["timestamp"])]

    def get_summary(self) -> str:
        facts = self.get_facts()
        if not facts:
            return ""
        return "Session Facts:\n" + "\n".join(f"- {fact}" for fact in facts)

    def _estimate_tokens(self) -> int:
        # Simple word-based token estimation
        total_words = 0
        for f in self._facts:
            total_words += len(f["fact"].split())
        return int(total_words * 1.3) # 1.3 multiplier to convert words to tokens roughly

    def _enforce_limit(self):
        while self._estimate_tokens() > self.limit_tokens and self._facts:
            # Score each entry: lowest timestamp is oldest (lowest score)
            # Evict the oldest
            self._facts.pop(0)
