import time
import re
import hashlib
from typing import Dict, Any, Optional


class CacheEntry:
    def __init__(self, raw_result: str, ttl_seconds: int):
        self.timestamp = time.time()
        self.ttl = ttl_seconds
        self.compressed_result = self._compress(raw_result)

    def is_expired(self) -> bool:
        return time.time() - self.timestamp > self.ttl

    def _compress(self, text: str) -> str:
        # If it's short, keep it
        if len(text) <= 350:
            return text

        # Parse test results if any (e.g. exit code or failed/passed counts)
        summary_lines = []

        # Look for pytest summary line (e.g., "=== 1 failed, 2 passed in 0.12s ===")
        pytest_match = re.search(r"===.*(?:passed|failed).*===", text)
        if pytest_match:
            summary_lines.append(f"Pytest summary: {pytest_match.group(0)}")

        # Look for traceback or failure details
        error_lines = []
        lines = text.splitlines()
        for line in lines:
            if "FAIL" in line or "ERROR" in line or line.startswith("E   "):
                error_lines.append(line)
                if len(error_lines) >= 5:  # Limit error lines
                    break

        if error_lines:
            summary_lines.append("Errors found:")
            summary_lines.extend(error_lines)

        # First 300 characters
        header = text[:300]

        summary = "\n".join(summary_lines)
        return f"{header}\n...[COMPRESSED]...\n{summary}"


def _make_cache_key(tool_name: str, args: Any = None) -> str:
    """Build a collision-safe cache key from tool name + hashed args."""
    if args is None:
        return tool_name
    # Stable hash of the args representation
    args_hash = hashlib.md5(repr(args).encode("utf-8")).hexdigest()[:8]
    return f"{tool_name}:{args_hash}"


class ToolResultCache:
    def __init__(self):
        self._cache: Dict[str, CacheEntry] = {}
        self._hits: int = 0
        self._misses: int = 0

    def set(self, key: str, raw_result: str, ttl_seconds: int):
        self._cache[key] = CacheEntry(raw_result, ttl_seconds)

    def get(self, key: str) -> Optional[str]:
        entry = self._cache.get(key)
        if not entry:
            self._misses += 1
            return None
        if entry.is_expired():
            del self._cache[key]
            self._misses += 1
            return None
        self._hits += 1
        return entry.compressed_result

    def clear(self):
        self._cache.clear()

    def stats(self) -> dict:
        """Return cache hit/miss stats and current entry count."""
        return {
            "hits": self._hits,
            "misses": self._misses,
            "entries": len(self._cache),
            "hit_rate": (
                round(self._hits / (self._hits + self._misses), 3)
                if (self._hits + self._misses) > 0
                else 0.0
            ),
        }
