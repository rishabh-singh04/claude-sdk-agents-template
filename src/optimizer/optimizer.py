"""
Optimizer — tries prompt variants and picks the winner by eval score.

Strategy (§9 of the architecture):
- Human-written prompt candidates
- One full pass through all variants
- Winner written to results/ and auto-saved to src/prompts/
- No auto-generation of prompts (bounded cost)
"""

import asyncio
import json
from pathlib import Path

from src.agent.test_writer_agent import TestWriterAgent
from src.eval.evaluator import Evaluator
from src.utils.logger import logger
from src.core.config import config


# ── Candidate system prompts ──────────────────────────────────────────

PROMPT_CANDIDATES: list[dict] = [
    {
        "name": "baseline",
        "prompt": (
            "You are a Python test writer. "
            "Generate pytest tests and make them pass."
        ),
    },
    {
        "name": "detailed",
        "prompt": (
            "You are an expert Python test writer specializing in pytest.\n"
            "Given a source file, your workflow is:\n"
            "1. Read and fully understand the source file\n"
            "2. Write tests covering: happy path, edge cases, error conditions\n"
            "3. Use pytest.raises() for exception testing\n"
            "4. Run: pytest <test_file>.py -v\n"
            "5. Analyze failures carefully\n"
            "6. Fix tests and re-run until ALL pass\n"
            "7. Aim for 80%+ line coverage"
        ),
    },
    {
        "name": "structured_thinking",
        "prompt": (
            "You are an expert Python test writer. Follow this EXACT process:\n\n"
            "STEP 1 - ANALYZE: Read the source file. List every function.\n"
            "STEP 2 - PLAN: For each function, plan tests for:\n"
            "  - Normal inputs\n"
            "  - Boundary values (0, empty, very large)\n"
            "  - Invalid inputs that should raise errors\n"
            "STEP 3 - WRITE: Write all tests in test_<filename>.py using pytest\n"
            "STEP 4 - RUN: Execute with: python -m pytest test_<filename>.py -v\n"
            "STEP 5 - FIX: If any tests fail, diagnose and fix them\n"
            "STEP 6 - VERIFY: Run again until exit code is 0\n\n"
            "Do not stop until all tests pass."
        ),
    },
    {
        "name": "terse",
        "prompt": "Write pytest tests. Run them. Fix failures. All tests must pass.",
    },
]


# ── Optimizer ─────────────────────────────────────────────────────────

class Optimizer:
    """
    Run the eval harness with each candidate prompt and keep the winner.
    """
    def __init__(self, dry_run: bool = False):
        self.dry_run = dry_run

    async def run(self) -> dict:
        logger.info("=" * 60)
        logger.info(f"⚡ Optimizer: Finding Best System Prompt {'(DRY RUN)' if self.dry_run else ''}")
        logger.info("=" * 60)

        results: list[dict] = []

        for candidate in PROMPT_CANDIDATES:
            name = candidate["name"]
            logger.info(f"\n🔬 Testing prompt variant: '{name}'")

            if self.dry_run:
                # Simulate a run
                eval_output = {
                    "average_score": 75.0 + len(name),  # fake score
                    "pass_rate": 50.0 + len(name) * 2,  # fake pass rate
                }
                logger.info("   [DRY RUN] Skipping actual eval call.")
            else:
                # Build a fresh agent with the candidate prompt
                agent = TestWriterAgent()
                agent.orchestrator.update_system_prompt(candidate["prompt"])

                evaluator = Evaluator(agent=agent)
                eval_output = await evaluator.run()

            results.append({
                "prompt_name": name,
                "prompt_text": candidate["prompt"],
                "average_score": eval_output["average_score"],
                "pass_rate": eval_output["pass_rate"],
            })

            logger.info(f"   Score: {eval_output['average_score']}/100")

        # ── Pick the winner ──
        # Tie-breaking: pass_rate as secondary sort key
        best = max(results, key=lambda r: (r["average_score"], r["pass_rate"]))
        baseline = next((r for r in results if r["prompt_name"] == "baseline"), results[0])

        improvement = best["average_score"] - baseline["average_score"]

        summary = {
            "all_results": results,
            "best_prompt_name": best["prompt_name"],
            "best_prompt_text": best["prompt_text"],
            "baseline_score": baseline["average_score"],
            "best_score": best["average_score"],
            "improvement": round(improvement, 1),
        }

        # ── Persist Results ──
        results_dir = Path("results")
        results_dir.mkdir(exist_ok=True)

        out_path = results_dir / "optimization_results.json"
        out_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")

        # ── Auto-save winning prompt ──
        if not self.dry_run:
            prompt_path = Path(config.SYSTEM_PROMPT_FILE)
            prompt_path.parent.mkdir(parents=True, exist_ok=True)
            prompt_path.write_text(best["best_prompt_text"], encoding="utf-8")
            logger.info(f"✅ Auto-saved winning prompt to {prompt_path}")

        logger.info("\n" + "=" * 60)
        logger.info("🏆 OPTIMIZATION RESULTS")
        logger.info("=" * 60)
        logger.info(f"Baseline score:  {baseline['average_score']}/100")
        logger.info(f"Best prompt:     '{best['prompt_name']}'")
        logger.info(f"Best score:      {best['average_score']}/100")
        logger.info(f"Improvement:     +{improvement:.1f} points")
        logger.info(f"💾 Saved to {out_path}")
        logger.info("=" * 60)

        return summary


async def main():
    optimizer = Optimizer()
    await optimizer.run()


if __name__ == "__main__":
    asyncio.run(main())