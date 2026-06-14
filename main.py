"""
main.py — CLI entry point.

Usage:
    uv run python main.py <source_file>          # run agent on a file
    uv run python main.py --batch <dir>          # run agent on all .py files in dir
    uv run python main.py --eval                 # run eval harness
    uv run python main.py --optimize             # run optimizer
    uv run python main.py --report               # show latest eval results
    uv run python main.py --version              # print version
"""

import asyncio
import json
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


def _get_version() -> str:
    try:
        pyproject = Path("pyproject.toml")
        if pyproject.exists():
            for line in pyproject.read_text(encoding="utf-8").splitlines():
                if line.startswith("version ="):
                    return line.split("=")[1].strip().strip('"').strip("'")
    except Exception:
        pass
    return "0.1.0 (unknown)"


def _print_usage():
    print(
        "Usage:\n"
        "  python main.py <source_file>   Run agent on a source file\n"
        "  python main.py --batch <dir>   Run agent on all .py files in directory\n"
        "  python main.py --eval          Run eval harness on all test cases\n"
        "  python main.py --optimize      Run prompt optimizer\n"
        "  python main.py --report        Pretty-print the latest eval results\n"
        "  python main.py --version       Show version\n"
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
    return result


async def run_batch(directory: str):
    """Discover all .py files in directory and run agent on each."""
    dir_path = Path(directory)
    if not dir_path.is_dir():
        print(f"Error: {directory} is not a valid directory.")
        sys.exit(1)

    py_files = list(dir_path.rglob("*.py"))
    # Exclude test files
    target_files = [f for f in py_files if not f.name.startswith("test_")]

    if not target_files:
        print(f"No non-test .py files found in {directory}")
        return

    print(f"📦 Batch mode: Found {len(target_files)} files in {directory}")
    
    results = []
    for i, file_path in enumerate(target_files, 1):
        print(f"\n[{i}/{len(target_files)}] Processing {file_path.name}...")
        try:
            from src.agent.test_writer_agent import TestWriterAgent
            agent = TestWriterAgent()
            res = await agent.generate_tests(str(file_path.resolve()))
            results.append(res)
        except Exception as e:
            print(f"❌ Failed processing {file_path.name}: {e}")
            results.append({"source_file": str(file_path), "test_file_created": False, "error": str(e)})

    # Summary table
    print("\n" + "=" * 60)
    print("📊 BATCH SUMMARY")
    print("=" * 60)
    print(f"{'Source File':<30} | {'Test Created'}")
    print("-" * 60)
    for r in results:
        name = Path(r["source_file"]).name
        status = "✅" if r.get("test_file_created") else "❌"
        print(f"{name:<30} | {status}")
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


def show_report():
    """Pretty-print the latest eval results."""
    report_file = Path("results/eval_results.json")
    if not report_file.exists():
        print("No eval results found. Run `python main.py --eval` first.")
        return
        
    try:
        data = json.loads(report_file.read_text(encoding="utf-8"))
        
        print("\n" + "=" * 60)
        print(f"📈 LATEST EVAL REPORT")
        print("=" * 60)
        print(f"Total Cases:   {data.get('total_cases', 0)}")
        print(f"Average Score: {data.get('average_score', 0)}/100")
        print(f"Pass Rate:     {data.get('pass_rate', 0)}%")
        
        failed = data.get("failed_cases", [])
        if failed:
            print(f"Failed Cases:  {', '.join(failed)}")
        
        print("\nDetailed Results:")
        print(f"{'Case Name':<20} | {'Score':<5} | {'Passed'}")
        print("-" * 50)
        
        for case in data.get("results", []):
            name = case.get("name", "Unknown")[:20]
            scores = case.get("scores", {})
            total = scores.get("total", 0)
            passed = "✅" if scores.get("tests_pass") else "❌"
            print(f"{name:<20} | {total:<5} | {passed}")
            
        print("=" * 60)
    except Exception as e:
        print(f"Error reading report: {e}")


def main():
    if len(sys.argv) < 2:
        _print_usage()
        sys.exit(1)

    arg = sys.argv[1]

    if arg == "--eval":
        asyncio.run(run_evals())
    elif arg == "--optimize":
        asyncio.run(run_optimizer())
    elif arg == "--report":
        show_report()
    elif arg == "--version" or arg == "-v":
        print(f"test-writer-agent version {_get_version()}")
    elif arg == "--batch":
        if len(sys.argv) < 3:
            print("Error: --batch requires a directory argument.")
            sys.exit(1)
        asyncio.run(run_batch(sys.argv[2]))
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
