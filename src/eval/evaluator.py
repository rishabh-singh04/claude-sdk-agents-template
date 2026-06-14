"""
Eval Harness — runs the agent on every test case and scores the output.

The harness treats the agent as a black box (§8 of the architecture).
It does not import agent internals; it gives the agent a task and scores
the output using metrics.py.
"""

import asyncio
import json
import time
from datetime import datetime
from pathlib import Path

from src.agent.test_writer_agent import TestWriterAgent
from src.eval.metrics import compute_score
from src.eval.test_cases import TEST_CASES
from src.utils.logger import logger


class Evaluator:
    """Runs a TestWriterAgent on each eval case and produces structured scores."""

    def __init__(self, agent: TestWriterAgent | None = None, concurrency_limit: int = 2):
        self.agent = agent or TestWriterAgent()
        self.semaphore = asyncio.Semaphore(concurrency_limit)

    async def evaluate_case(self, case: dict) -> dict:
        """Run the agent on one test case and return a score dict."""
        async with self.semaphore:
            logger.info(f"📂 Eval case: {case['name']}")

            start = time.time()
            await self.agent.generate_tests(case["source_file"])
            elapsed = round(time.time() - start, 1)

            scores = compute_score(
                test_file=case["expected_test_file"],
                source_file=case["source_file"],
                expected_functions=case["expected_functions"],
                must_handle_edge_cases=case.get("must_handle_edge_cases", False),
                min_line_coverage=case.get("min_line_coverage", 0.80),
            )

            result = {
                "name": case["name"],
                "elapsed_seconds": elapsed,
                "scores": scores,
            }

            logger.info(
                f"   ⏱  {elapsed}s  |  📊 {scores['total']}/100  |  "
                f"✅ pass={scores['tests_pass']}"
            )
            return result

    async def run(self) -> dict:
        """Run all eval cases and return an aggregate summary."""
        logger.info("=" * 60)
        logger.info("🧪 Running Eval Harness")
        logger.info("=" * 60)

        tasks = [self.evaluate_case(case) for case in TEST_CASES]
        results = await asyncio.gather(*tasks)

        avg_score = sum(r["scores"]["total"] for r in results) / len(results) if results else 0.0
        pass_rate = (
            sum(1 for r in results if r["scores"]["tests_pass"]) / len(results) if results else 0.0
        )
        
        # Identify failed cases (arbitrary threshold < 80 for "failed")
        failed_cases = [r["name"] for r in results if r["scores"]["total"] < 80]

        summary = {
            "average_score": round(avg_score, 1),
            "pass_rate": round(pass_rate * 100, 1),
            "total_cases": len(results),
            "failed_cases": failed_cases,
            "results": results,
        }

        # Persist to disk
        results_dir = Path("results")
        results_dir.mkdir(exist_ok=True)
        
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        output_path = results_dir / f"eval_results_{timestamp}.json"
        output_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")
        
        # Also maintain a symlink-like or fixed "latest" file for --report functionality
        latest_path = results_dir / "eval_results.json"
        latest_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")

        logger.info("=" * 60)
        logger.info(
            f"📈 OVERALL  avg={avg_score:.1f}/100  pass_rate={pass_rate*100:.0f}%"
        )
        logger.info(f"💾 Saved to {output_path}")
        logger.info("=" * 60)

        return summary


async def main():
    evaluator = Evaluator()
    await evaluator.run()


if __name__ == "__main__":
    asyncio.run(main())