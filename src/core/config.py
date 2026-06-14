"""
Central configuration — all tuneable knobs in one place.

Every field can be overridden by an environment variable of the same name
(or via the .env file at the project root).
"""

from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

# Resolve the prompts directory once, relative to this file's location.
_PROMPTS_DIR = Path(__file__).parent.parent / "prompts"


class AgentSettings(BaseSettings):
    # ------------------------------------------------------------------
    # Anthropic API
    # ------------------------------------------------------------------
    anthropic_api_key: str = Field(default="", validation_alias="ANTHROPIC_API_KEY")

    # ------------------------------------------------------------------
    # Models
    # ------------------------------------------------------------------
    MODEL_AGENT: str = "claude-3-5-sonnet-20241022"
    MODEL_EVAL: str = "claude-3-5-haiku-20241022"

    # ------------------------------------------------------------------
    # Enabled tools (names must match tool_registry registrations)
    # ------------------------------------------------------------------
    ENABLED_TOOLS: list[str] = [
        "read_file",
        "write_file",
        "run_bash",
        "edit_file",
        "task_status",
    ]

    # ------------------------------------------------------------------
    # Token budgets
    # ------------------------------------------------------------------
    HISTORY_TOKEN_BUDGET: int = 4000
    SESSION_MEMORY_LIMIT: int = 500
    WORKING_MEMORY_LIMIT: int = 200

    # ------------------------------------------------------------------
    # TTLs for the tool-result cache (seconds)
    # ------------------------------------------------------------------
    TOOL_CACHE_TTL_FILE: int = 60   # file reads
    TOOL_CACHE_TTL_BASH: int = 30   # shell / pytest results

    # ------------------------------------------------------------------
    # Tool safety limits
    # ------------------------------------------------------------------
    # Maximum bytes read_file will return; content above this is truncated.
    MAX_FILE_READ_BYTES: int = 102_400  # 100 KB

    # Hard wall-clock timeout for run_bash (seconds).
    BASH_TIMEOUT: int = 60

    # Allowlist prefixes for run_bash.  Only commands whose first token
    # matches one of these are permitted.  Set to ["*"] to disable the
    # allowlist (not recommended for production).
    BASH_ALLOWED_PREFIXES: list[str] = [
        "pytest",
        "python",
        "python3",
        "uv",
        "pip",
        "echo",
        "cat",
        "ls",
        "dir",
        "coverage",
    ]

    # ------------------------------------------------------------------
    # Agent retry settings
    # ------------------------------------------------------------------
    # Maximum number of times the Orchestrator will retry a failed SDK call.
    MAX_AGENT_RETRIES: int = 3

    # ------------------------------------------------------------------
    # UI / streaming
    # ------------------------------------------------------------------
    STREAM_ENABLED: bool = True
    SYSTEM_PROMPT_FILE: str = str(_PROMPTS_DIR / "test_writer.md")

    # ------------------------------------------------------------------
    # Pydantic-settings config
    # ------------------------------------------------------------------
    model_config = SettingsConfigDict(
        env_file=".env",
        extra="ignore",
    )


config = AgentSettings()
