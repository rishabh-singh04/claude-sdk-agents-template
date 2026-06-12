"""
main.py — CLI entry point.

Usage:
    uv run python main.py <source_file>          # run agent on a file
    uv run python main.py --eval                  # run eval harness
    uv run python main.py --optimize              # run optimizer
"""

import asyncio
import sys
from pathlib import Path

from dotenv import load_dotenv

# Reconfigure stdout/stderr to UTF-8 to handle emojis/unicode on Windows
try:
    sys.stdout.reconfigure(encoding='utf-8')
    sys.stderr.reconfigure(encoding='utf-8')
except AttributeError:
    pass

load_dotenv()


def _print_usage():
    print(
        "Usage:\n"
        "  python main.py <source_file>   Run agent on a source file\n"
        "  python main.py --eval          Run eval harness on all test cases\n"
        "  python main.py --optimize      Run prompt optimizer\n"
    )


async def run_agent(source_file: str):
    """Run the TestWriterAgent on a single source file."""
    from src.agent.test_writer_agent import TestWriterAgent

    agent = TestWriterAgent()
    result = await agent.generate_tests(source_file)

    print("\n" + "=" * 60)
    print("✅ Agent run complete")
    print(f"   Source:  {result['source_file']}")
    print(f"   Tests:   {result['test_file']}")
    print(f"   Created: {result['test_file_created']}")
    print("=" * 60)


async def run_evals():
    """Run the evaluation harness on all test cases."""
    from src.eval.evaluator import Evaluator

    evaluator = Evaluator()
    await evaluator.run()


async def run_optimizer():
    """Run the prompt optimizer."""
    from src.optimizer.optimizer import Optimizer

    optimizer = Optimizer()
    await optimizer.run()


def main():
    if len(sys.argv) < 2:
        _print_usage()
        sys.exit(1)

    arg = sys.argv[1]

    if arg == "--eval":
        asyncio.run(run_evals())
    elif arg == "--optimize":
        asyncio.run(run_optimizer())
    elif arg == "--help" or arg == "-h":
        _print_usage()
    else:
        # Treat argument as a source file path
        source = Path(arg)
        if not source.exists():
            print(f"Error: File not found: {arg}")
            sys.exit(1)
        asyncio.run(run_agent(str(source.resolve())))


if __name__ == "__main__":
    main()
