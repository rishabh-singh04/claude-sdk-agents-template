"""
Scoring functions for the eval harness.

Each function takes a test file path (and optionally a source file / metadata)
and returns a single score.  All functions are pure — no agent or SDK imports.
"""

import ast
import subprocess
from pathlib import Path


def file_created(test_file: str) -> bool:
    """Did the test file get created at the expected path?"""
    return Path(test_file).exists()


def syntax_valid(test_file: str) -> bool:
    """Does the test file parse without syntax errors?"""
    path = Path(test_file)
    if not path.exists():
        return False
    try:
        ast.parse(path.read_text(encoding="utf-8"))
        return True
    except SyntaxError:
        return False


def function_coverage(test_file: str, expected_functions: list[str]) -> float:
    """What fraction of expected source functions appear in the test file?"""
    path = Path(test_file)
    if not path.exists() or not expected_functions:
        return 0.0
    content = path.read_text(encoding="utf-8")
    found = sum(1 for fn in expected_functions if fn in content)
    return found / len(expected_functions)


def edge_case_coverage(test_file: str) -> bool:
    """Are exception / boundary-value tests present?"""
    path = Path(test_file)
    if not path.exists():
        return False
    content = path.read_text(encoding="utf-8")
    return "pytest.raises" in content or "raises" in content


def tests_pass(test_file: str) -> bool:
    """Does `pytest <test_file>` exit with code 0?"""
    if not Path(test_file).exists():
        return False
    try:
        result = subprocess.run(
            ["python", "-m", "pytest", test_file, "-q", "--tb=short"],
            capture_output=True,
            text=True,
            timeout=30,
        )
        return result.returncode == 0
    except Exception:
        return False


def compute_score(
    test_file: str,
    expected_functions: list[str],
    must_handle_edge_cases: bool = False,
) -> dict:
    """
    Compute a composite score (0-100) using the five metrics from the architecture.

    Weights (from AGENT_ARCHITECTURE.md §8):
        File Created     20 %
        Syntax Valid     15 %
        Function Cov.    25 %
        Edge-Case Cov.   20 %
        Tests Pass       20 %
    """
    created = file_created(test_file)
    syntax = syntax_valid(test_file) if created else False
    fn_cov = function_coverage(test_file, expected_functions) if created else 0.0
    edge = edge_case_coverage(test_file) if (created and must_handle_edge_cases) else True
    passing = tests_pass(test_file) if created else False

    total = (
        20 * int(created)
        + 15 * int(syntax)
        + 25 * fn_cov
        + 20 * int(edge)
        + 20 * int(passing)
    )

    return {
        "file_created": created,
        "syntax_valid": syntax,
        "function_coverage": round(fn_cov, 2),
        "edge_case_coverage": edge,
        "tests_pass": passing,
        "total": round(total, 1),
    }