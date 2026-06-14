"""
Scoring functions for the eval harness.

Each function takes a test file path (and optionally a source file / metadata)
and returns a single score.  All functions are pure — no agent or SDK imports.
"""

import ast
import json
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
    try:
        tree = ast.parse(path.read_text(encoding="utf-8"))
    except SyntaxError:
        return 0.0

    found_funcs = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef) and node.name.startswith("test_"):
            for child in ast.walk(node):
                if isinstance(child, ast.Name) and child.id in expected_functions:
                    found_funcs.add(child.id)
                elif isinstance(child, ast.Attribute) and child.attr in expected_functions:
                    found_funcs.add(child.attr)

    found = len(found_funcs.intersection(expected_functions))
    return found / len(expected_functions)


def edge_case_coverage(test_file: str) -> bool:
    """Are exception / boundary-value tests present?"""
    path = Path(test_file)
    if not path.exists():
        return False
    try:
        content = path.read_text(encoding="utf-8")
        tree = ast.parse(content)
    except SyntaxError:
        return False

    if "pytest.raises(" in content:
        return True

    # Look for boundary patterns in AST
    for node in ast.walk(tree):
        if isinstance(node, ast.Compare):
            for comparator in node.comparators:
                if isinstance(comparator, ast.Constant):
                    if comparator.value in (0, "", None):
                        return True
                elif isinstance(comparator, ast.List) and len(comparator.elts) == 0:
                    return True
                elif isinstance(comparator, ast.Dict) and len(comparator.keys) == 0:
                    return True
    return False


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


def line_coverage(test_file: str, source_file: str) -> float:
    """Run pytest --cov on the test file to find line coverage of source_file."""
    if not Path(test_file).exists() or not Path(source_file).exists():
        return 0.0
    try:
        subprocess.run(
            [
                "python", "-m", "pytest", test_file,
                f"--cov={Path(source_file).stem}",
                "--cov-report=json:coverage.json",
                "-q"
            ],
            capture_output=True,
            timeout=30,
        )
        cov_file = Path("coverage.json")
        if not cov_file.exists():
            return 0.0
            
        with open(cov_file, "r") as f:
            data = json.load(f)
            
        source_name = Path(source_file).name
        for file_path, file_data in data.get("files", {}).items():
            if file_path.endswith(source_name):
                summary = file_data.get("summary", {})
                return summary.get("percent_covered", 0.0) / 100.0
        return 0.0
    except Exception:
        return 0.0
    finally:
        Path("coverage.json").unlink(missing_ok=True)
        Path(".coverage").unlink(missing_ok=True)


def compute_score(
    test_file: str,
    source_file: str,
    expected_functions: list[str],
    must_handle_edge_cases: bool = False,
    min_line_coverage: float = 0.0,
) -> dict:
    """
    Compute a composite score (0-100) using the metrics.

    Weights:
        File Created     15 %
        Syntax Valid     15 %
        Function Cov.    20 %
        Edge-Case Cov.   20 %
        Tests Pass       20 %
        Line Cov.        10 %
    """
    created = file_created(test_file)
    syntax = syntax_valid(test_file) if created else False
    fn_cov = function_coverage(test_file, expected_functions) if created else 0.0
    edge = edge_case_coverage(test_file) if (created and must_handle_edge_cases) else True
    passing = tests_pass(test_file) if created else False
    l_cov = line_coverage(test_file, source_file) if created else 0.0

    l_cov_score = 0.0
    if min_line_coverage > 0:
        l_cov_score = min(1.0, l_cov / min_line_coverage)
    else:
        l_cov_score = l_cov

    total = (
        15 * int(created)
        + 15 * int(syntax)
        + 20 * fn_cov
        + 20 * int(edge)
        + 20 * int(passing)
        + 10 * l_cov_score
    )

    return {
        "file_created": created,
        "syntax_valid": syntax,
        "function_coverage": round(fn_cov, 2),
        "edge_case_coverage": edge,
        "tests_pass": passing,
        "line_coverage": round(l_cov, 2),
        "total": round(total, 1),
    }