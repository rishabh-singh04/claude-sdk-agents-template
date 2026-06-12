"""
TestWriterAgent — generates pytest tests for a given source file.

Workflow: read source → write test file → run pytest → fix failures → repeat.
"""

from pathlib import Path

from src.agent.base_agent import BaseAgent
from src.core.config import config


def _load_prompt() -> str:
    """Load the test-writer system prompt from the prompts directory."""
    prompt_path = Path(config.SYSTEM_PROMPT_FILE)
    if prompt_path.exists():
        return prompt_path.read_text(encoding="utf-8").strip()
    return (
        "You are an expert Python test engineer. "
        "Write pytest tests, run them, fix failures until all pass."
    )


class TestWriterAgent(BaseAgent):
    """Agent that writes, runs, and fixes pytest tests for a source file."""

    def __init__(self):
        super().__init__(system_prompt=_load_prompt())

    async def generate_tests(self, source_file: str) -> dict:
        """
        Generate tests for *source_file*.

        Returns a result dict with messages and metadata.
        """
        source_path = Path(source_file).resolve()
        work_dir = str(source_path.parent)

        task = (
            f"Generate comprehensive pytest tests for: {source_path}\n\n"
            "Requirements:\n"
            "1. Read the source file first.\n"
            f"2. Create test_{source_path.name} in the same directory.\n"
            "3. Run pytest -v on the test file.\n"
            "4. If any tests fail, fix them.\n"
            "5. Continue until ALL tests pass.\n"
            "6. Cover happy paths, edge cases, and error handling.\n"
        )

        result = await self.run(task, cwd=work_dir)

        # Enrich the result with file metadata
        test_file = source_path.parent / f"test_{source_path.name}"
        result["source_file"] = str(source_path)
        result["test_file"] = str(test_file)
        result["test_file_created"] = test_file.exists()

        return result