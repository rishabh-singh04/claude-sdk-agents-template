"""
Eval test-case definitions.

Each entry describes a source file to test, the expected test file path,
the functions the agent should cover, and whether edge-case handling is required.

Adding a new case = appending one dict.  No code changes elsewhere.
"""

from pathlib import Path

# Resolve the samples directory relative to this file
_SAMPLES_DIR = Path(__file__).resolve().parent.parent / "data" / "samples"

TEST_CASES: list[dict] = [
    {
        "name": "Calculator",
        "source_file": str(_SAMPLES_DIR / "calculator.py"),
        "expected_test_file": str(_SAMPLES_DIR / "test_calculator.py"),
        "expected_functions": ["add", "subtract", "divide"],
        "must_handle_edge_cases": True,   # divide-by-zero
        "min_line_coverage": 0.80,
    },
    {
        "name": "String Utils",
        "source_file": str(_SAMPLES_DIR / "string_utils.py"),
        "expected_test_file": str(_SAMPLES_DIR / "test_string_utils.py"),
        "expected_functions": ["reverse_string", "count_vowels"],
        "must_handle_edge_cases": False,
        "min_line_coverage": 0.80,
    },
    {
        "name": "Data Processor",
        "source_file": str(_SAMPLES_DIR / "data_processor.py"),
        "expected_test_file": str(_SAMPLES_DIR / "test_data_processor.py"),
        "expected_functions": ["average"],
        "must_handle_edge_cases": True,   # empty-list ValueError
        "min_line_coverage": 0.80,
    },
    {
        "name": "Bank Account",
        "source_file": str(_SAMPLES_DIR / "bank_account.py"),
        "expected_test_file": str(_SAMPLES_DIR / "test_bank_account.py"),
        "expected_functions": ["deposit", "withdraw", "get_balance", "__repr__"],
        "must_handle_edge_cases": True,   # negative deposit/withdraw, insufficient funds
        "min_line_coverage": 0.85,
    },
]