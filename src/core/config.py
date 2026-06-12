import os
from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import Field

class AgentSettings(BaseSettings):
    # Anthropic API Config
    anthropic_api_key: str = Field(default="", validation_alias="ANTHROPIC_API_KEY")

    # Models
    MODEL_AGENT: str = "claude-3-5-sonnet-20241022"
    MODEL_EVAL: str = "claude-3-5-haiku-20241022"

    # Enabled tools
    ENABLED_TOOLS: list[str] = ["read_file", "write_file", "run_bash", "edit_file", "task_status"]

    # Limits and Budgets
    HISTORY_TOKEN_BUDGET: int = 4000
    SESSION_MEMORY_LIMIT: int = 500
    WORKING_MEMORY_LIMIT: int = 200

    # TTLs for caching
    TOOL_CACHE_TTL_FILE: int = 60
    TOOL_CACHE_TTL_BASH: int = 30

    # UI Options
    STREAM_ENABLED: bool = True
    SYSTEM_PROMPT_FILE: str = str(Path(__file__).parent.parent / "prompts" / "test_writer.md")

    model_config = SettingsConfigDict(
        env_file=".env",
        extra="ignore"
    )

config = AgentSettings()
