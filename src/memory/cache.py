import time
import re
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
                if len(error_lines) >= 5: # Limit error lines
                    break
        
        if error_lines:
            summary_lines.append("Errors found:")
            summary_lines.extend(error_lines)

        # First 300 characters
        header = text[:300]
        
        summary = "\n".join(summary_lines)
        return f"{header}\n...[COMPRESSED]...\n{summary}"


class ToolResultCache:
    def __init__(self):
        self._cache: Dict[str, CacheEntry] = {}

    def set(self, key: str, raw_result: str, ttl_seconds: int):
        self._cache[key] = CacheEntry(raw_result, ttl_seconds)

    def get(self, key: str) -> Optional[str]:
        entry = self._cache.get(key)
        if not entry:
            return None
        if entry.is_expired():
            del self._cache[key]
            return None
        return entry.compressed_result

    def clear(self):
        self._cache.clear()
