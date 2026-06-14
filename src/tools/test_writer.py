import subprocess
import warnings
from pathlib import Path
from typing import Any, Dict, List

from src.tools.registry import Tool, tool_registry
from src.core.config import config

# Commands that RunBashTool is allowed to execute (prefix-matched)
_ALLOWED_COMMAND_PREFIXES: List[str] = [
    "pytest",
    "python -m pytest",
    "python -m py.test",
    "uv run pytest",
    "uv run python -m pytest",
]


def _is_command_allowed(command: str) -> bool:
    """Return True if the command starts with one of the allowed prefixes."""
    stripped = command.strip()
    return any(stripped.startswith(prefix) for prefix in _ALLOWED_COMMAND_PREFIXES)


class ReadFileTool(Tool):
    @property
    def name(self) -> str:
        return "read_file"

    @property
    def description(self) -> str:
        return "Read whole content of target source file."

    @property
    def input_schema(self) -> Dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "path": {"type": "string", "description": "Absolute or relative path to the file"}
            },
            "required": ["path"]
        }

    async def execute(self, path: str) -> str:
        p = Path(path)
        if not p.exists():
            return f"Error: File {path} does not exist"

        size = p.stat().st_size
        max_bytes = config.MAX_FILE_READ_BYTES
        if size > max_bytes:
            content = p.read_bytes()[:max_bytes].decode("utf-8", errors="replace")
            return (
                f"{content}\n\n"
                f"...[TRUNCATED — file is {size} bytes; showing first {max_bytes} bytes]..."
            )
        return p.read_text(encoding="utf-8")


class WriteFileTool(Tool):
    @property
    def name(self) -> str:
        return "write_file"

    @property
    def description(self) -> str:
        return "Create/overwrite file with given content."

    @property
    def input_schema(self) -> Dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "path": {"type": "string", "description": "Path to write the file"},
                "content": {"type": "string", "description": "Text content to write"}
            },
            "required": ["path", "content"]
        }

    async def execute(self, path: str, content: str) -> str:
        p = Path(path)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content, encoding="utf-8")
        return f"Successfully wrote to {path}"


class RunBashTool(Tool):
    @property
    def name(self) -> str:
        return "run_bash"

    @property
    def description(self) -> str:
        return "Run a pytest command and return output."

    @property
    def input_schema(self) -> Dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "command": {"type": "string", "description": "Shell command to run (must start with pytest or python -m pytest)"}
            },
            "required": ["command"]
        }

    async def execute(self, command: str) -> str:
        if not _is_command_allowed(command):
            return (
                f"Error: Command not permitted. Allowed prefixes: "
                + ", ".join(f'"{p}"' for p in _ALLOWED_COMMAND_PREFIXES)
            )
        try:
            res = subprocess.run(
                command,
                shell=True,
                capture_output=True,
                text=True,
                timeout=config.BASH_TIMEOUT,
            )
            out = res.stdout or ""
            err = res.stderr or ""
            return f"Exit code: {res.returncode}\nSTDOUT:\n{out}\nSTDERR:\n{err}"
        except Exception as e:
            return f"Execution failed: {str(e)}"


class EditFileTool(Tool):
    @property
    def name(self) -> str:
        return "edit_file"

    @property
    def description(self) -> str:
        return "Replace target lines of file with new content."

    @property
    def input_schema(self) -> Dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "path": {"type": "string", "description": "Path to the file"},
                "old_text": {"type": "string", "description": "Exact text block to replace"},
                "new_text": {"type": "string", "description": "New text block to insert"}
            },
            "required": ["path", "old_text", "new_text"]
        }

    async def execute(self, path: str, old_text: str, new_text: str) -> str:
        p = Path(path)
        if not p.exists():
            return f"Error: File {path} does not exist"
        content = p.read_text(encoding="utf-8")
        if old_text not in content:
            return "Error: old_text not found in file content."

        occurrences = content.count(old_text)
        if occurrences > 1:
            warnings.warn(
                f"EditFileTool: old_text appears {occurrences} times in {path}. "
                "Only the first occurrence will be replaced — remaining copies may be stale.",
                stacklevel=2,
            )

        new_content = content.replace(old_text, new_text, 1)
        p.write_text(new_content, encoding="utf-8")
        return f"Successfully updated {path}" + (
            f" (⚠ {occurrences - 1} other occurrence(s) left unchanged)" if occurrences > 1 else ""
        )


class TaskStatusTool(Tool):
    @property
    def name(self) -> str:
        return "task_status"

    @property
    def description(self) -> str:
        return "Update current subtask status in memory."

    @property
    def input_schema(self) -> Dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "status": {"type": "string", "description": "Short description of the current task status/progress"}
            },
            "required": ["status"]
        }

    async def execute(self, status: str) -> str:
        # Working memory is updated via the orchestrator.
        # We will return the status message which can be captured by the memory manager.
        return f"Status updated to: {status}"


# Register all tools
tool_registry.register(ReadFileTool())
tool_registry.register(WriteFileTool())
tool_registry.register(RunBashTool())
tool_registry.register(EditFileTool())
tool_registry.register(TaskStatusTool())
