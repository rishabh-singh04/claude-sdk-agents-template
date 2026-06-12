from typing import Dict, Any

class WorkingMemory:
    def __init__(self, limit_tokens: int = 200):
        self._data: Dict[str, Any] = {}
        self.limit_tokens = limit_tokens

    def set(self, key: str, value: Any):
        self._data[key] = value

    def get(self, key: str, default: Any = None) -> Any:
        return self._data.get(key, default)

    def clear(self):
        self._data.clear()

    def get_summary(self) -> str:
        if not self._data:
            return ""
        items = [f"{k}: {v}" for k, v in self._data.items()]
        return "\n".join(items)
