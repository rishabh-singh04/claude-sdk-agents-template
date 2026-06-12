# 🤖 Claude Agent SDK — Complete Build Guide (From Scratch)

> A plain-English explanation + step-by-step roadmap to build, evaluate, and optimize a working agent for the assignment.

---

## PART 1 — What Is This Assignment Asking You To Do? (Simple English)

### The Big Picture

They want you to build an **AI agent** — not just a chatbot that answers one question, but a program that:
1. Gets a task
2. **Thinks, takes actions, checks results, and keeps going** until the task is done
3. Uses Anthropic's official **Agent SDK** (not just raw API calls)

Think of it like the difference between:
- **Raw API (NOT allowed):** You ask Claude "fix this bug" → it gives you text → you copy-paste manually → done.
- **Agent SDK (REQUIRED):** You tell Claude "fix this bug" → it **reads the file itself**, **edits it**, **runs tests**, checks if they pass, fixes again if not → done, all automatically.

---

### The 3 Things You Must Build

#### 1. 🤖 The Agent
A working program that does something useful autonomously (multi-step, uses tools).

**Example — Test Writer Agent:**
- You give it a Python file like `calculator.py`
- It reads the file → writes `test_calculator.py` → runs the tests → sees failures → fixes the tests → runs again → keeps going until all tests pass

#### 2. 📊 The Eval Harness
A way to **measure how good your agent is** automatically.

**Example — Test Writer Evals:**
- Run the agent on 5 different source files
- Score each run: Did it write tests? Did they pass? Did it cover edge cases?
- Output a score like: `3/5 tasks passed, avg coverage 72%`

#### 3. ⚡ The Optimizer
A loop that **uses the eval scores to improve the agent** automatically.

**Example — Optimizer:**
- Run evals → score is 60% → tweak the system prompt → run evals again → score is 80% → keep the better prompt
- Show before/after results as proof it improved

---

### What You Are NOT Building
- ❌ A chatbot UI
- ❌ Something that just calls `client.messages.create()` in a loop (that's the raw API — disqualified)
- ❌ A one-shot script that runs once and exits

---

## PART 2 — Understanding the Claude Agent SDK

### What Is It?

The Claude Agent SDK is Anthropic's framework that gives Claude **built-in tools** and an **automatic agent loop**. It's the same engine powering Claude Code.

```
Raw API (you manage everything):
  You → send prompt → Claude replies → you call tool → you send result back → repeat forever manually

Agent SDK (Claude manages itself):
  You → give task → Claude reads files, runs bash, edits code, loops until done → you get result
```

### Install It (Python)

```bash
pip install claude-agent-sdk
```

### Simplest Possible Example

```python
import asyncio
from claude_agent_sdk import query, ClaudeAgentOptions

async def main():
    async for message in query(
        prompt="List all .py files in this folder",
        options=ClaudeAgentOptions(allowed_tools=["Bash", "Glob"]),
    ):
        if hasattr(message, "result"):
            print(message.result)

asyncio.run(main())
```

Claude will:
1. Call the `Bash` tool to run `ls *.py`
2. Read the result
3. Format an answer
4. Return it — all by itself, no loop code from you

---

## PART 3 — The Recommended Agent To Build: Test Writer Agent

This is the cleanest, most measurable agent for this assignment. Here's why:
- **Easy to eval:** Tests either pass or they don't. Binary score.
- **No external services:** Runs entirely locally.
- **Clearly agentic:** Multi-step (read → write → run → fix → repeat).
- **Impressive demo:** You can show before/after test results on screen.

---

## PART 4 — Complete Project Structure

```
test-writer-agent/
│
├── README.md                    ← Your write-up for submission
├── .env                         ← ANTHROPIC_API_KEY goes here
├── requirements.txt             ← Python dependencies
│
├── agent/
│   └── test_writer.py           ← The main agent (uses Claude Agent SDK)
│
├── eval/
│   ├── run_evals.py             ← Runs all test cases, outputs scores
│   └── test_cases/              ← Sample source files to test against
│       ├── calculator.py
│       ├── string_utils.py
│       └── data_processor.py
│
├── optimizer/
│   └── optimize.py              ← Tries different prompts, picks the best one
│
└── results/
    ├── baseline_results.json    ← Before optimization scores
    └── optimized_results.json   ← After optimization scores
```

---

## PART 5 — Step-by-Step Build Plan

### Step 0: Setup (30 minutes)

**0.1 — Get your API key**
- Go to https://console.anthropic.com
- Create an account → get free starter credits
- Copy your `ANTHROPIC_API_KEY`

**0.2 — Set up Python environment**
```bash
mkdir test-writer-agent
cd test-writer-agent
python -m venv venv
source venv/bin/activate        # Mac/Linux
# venv\Scripts\activate         # Windows
pip install claude-agent-sdk pytest python-dotenv
```

**0.3 — Create `.env` file**
```
ANTHROPIC_API_KEY=sk-ant-your-key-here
```

**0.4 — Test the SDK works**
```python
# test_setup.py
import asyncio
from claude_agent_sdk import query, ClaudeAgentOptions

async def main():
    async for msg in query(
        prompt="Say hello",
        options=ClaudeAgentOptions(allowed_tools=[]),
    ):
        print(msg)

asyncio.run(main())
```
Run it: `python test_setup.py` — if you see output, you're good.

---

### Step 1: Build the Agent (2-3 hours)

**File: `agent/test_writer.py`**

This is your core agent. It takes a source file path and writes + runs tests until they pass.

```python
import asyncio
import os
from pathlib import Path
from claude_agent_sdk import query, ClaudeAgentOptions
from dotenv import load_dotenv

load_dotenv()

SYSTEM_PROMPT = """You are an expert Python test writer.
When given a source file, you will:
1. Read the file carefully
2. Write comprehensive pytest tests in a new file named test_<filename>
3. Run the tests with: pytest test_<filename>.py -v
4. If tests fail, fix them
5. Keep iterating until all tests pass
6. Aim for at least 80% code coverage
Write tests for normal cases, edge cases, and error cases."""

async def write_tests_for_file(source_file: str) -> dict:
    """Run the agent on a source file. Returns a result dict."""
    
    source_path = Path(source_file).resolve()
    work_dir = str(source_path.parent)
    
    prompt = f"""Write comprehensive pytest tests for the file: {source_path}
    
Work in the directory: {work_dir}
The test file should be named: test_{source_path.name}

Read the source file first, then write tests, then run them, then fix any failures."""

    messages = []
    
    async for message in query(
        prompt=prompt,
        options=ClaudeAgentOptions(
            allowed_tools=["Read", "Write", "Edit", "Bash"],
            system_prompt=SYSTEM_PROMPT,
            cwd=work_dir,
        ),
    ):
        messages.append(str(message))
        print(f"  → {message}")   # live progress

    # Check if test file was created and tests pass
    test_file = source_path.parent / f"test_{source_path.name}"
    success = test_file.exists()
    
    return {
        "source_file": source_file,
        "test_file": str(test_file),
        "test_file_created": success,
        "messages": messages,
    }


if __name__ == "__main__":
    import sys
    file = sys.argv[1] if len(sys.argv) > 1 else "eval/test_cases/calculator.py"
    result = asyncio.run(write_tests_for_file(file))
    print("\n✅ Done:", result["test_file_created"])
```

---

### Step 2: Create Sample Source Files for Testing (30 minutes)

These are the files your agent will write tests for.

**File: `eval/test_cases/calculator.py`**
```python
def add(a, b):
    return a + b

def subtract(a, b):
    return a - b

def multiply(a, b):
    return a * b

def divide(a, b):
    if b == 0:
        raise ValueError("Cannot divide by zero")
    return a / b
```

**File: `eval/test_cases/string_utils.py`**
```python
def reverse_string(s):
    return s[::-1]

def count_vowels(s):
    return sum(1 for c in s.lower() if c in "aeiou")

def is_palindrome(s):
    cleaned = s.lower().replace(" ", "")
    return cleaned == cleaned[::-1]

def capitalize_words(s):
    return " ".join(word.capitalize() for word in s.split())
```

**File: `eval/test_cases/data_processor.py`**
```python
def filter_positives(numbers):
    return [n for n in numbers if n > 0]

def calculate_average(numbers):
    if not numbers:
        raise ValueError("Cannot average empty list")
    return sum(numbers) / len(numbers)

def find_duplicates(items):
    seen = set()
    duplicates = set()
    for item in items:
        if item in seen:
            duplicates.add(item)
        seen.add(item)
    return list(duplicates)
```

---

### Step 3: Build the Eval Harness (1-2 hours)

**File: `eval/run_evals.py`**

This runs your agent on every test case and measures the results.

```python
import asyncio
import subprocess
import json
import time
from pathlib import Path
import sys
sys.path.append(str(Path(__file__).parent.parent))

from agent.test_writer import write_tests_for_file

# Define test cases with expected outcomes
TEST_CASES = [
    {
        "name": "Calculator",
        "file": "eval/test_cases/calculator.py",
        "expected_functions": ["add", "subtract", "multiply", "divide"],
        "must_handle_edge_cases": True,   # divide by zero
    },
    {
        "name": "String Utils",
        "file": "eval/test_cases/string_utils.py",
        "expected_functions": ["reverse_string", "count_vowels", "is_palindrome"],
        "must_handle_edge_cases": False,
    },
    {
        "name": "Data Processor",
        "file": "eval/test_cases/data_processor.py",
        "expected_functions": ["filter_positives", "calculate_average", "find_duplicates"],
        "must_handle_edge_cases": True,   # empty list
    },
]


def score_test_file(test_file: str, source_file: str, test_case: dict) -> dict:
    """Score a generated test file on multiple dimensions."""
    
    scores = {}
    test_path = Path(test_file)
    
    # Metric 1: Did the test file get created?
    scores["file_created"] = test_path.exists()
    if not scores["file_created"]:
        return {**scores, "tests_pass": False, "coverage": 0, "total": 0}
    
    content = test_path.read_text()
    
    # Metric 2: Does it import pytest?
    scores["uses_pytest"] = "import pytest" in content or "from pytest" in content
    
    # Metric 3: Does it test all expected functions?
    functions_tested = sum(
        1 for fn in test_case["expected_functions"] 
        if fn in content
    )
    scores["function_coverage"] = functions_tested / len(test_case["expected_functions"])
    
    # Metric 4: Does it handle edge cases?
    if test_case["must_handle_edge_cases"]:
        scores["edge_cases"] = "raises" in content or "pytest.raises" in content
    else:
        scores["edge_cases"] = True   # not required, auto-pass
    
    # Metric 5: Do the tests actually pass?
    try:
        result = subprocess.run(
            ["python", "-m", "pytest", test_file, "-v", "--tb=short", "-q"],
            capture_output=True, text=True, timeout=30
        )
        scores["tests_pass"] = result.returncode == 0
        scores["pytest_output"] = result.stdout[-500:]  # last 500 chars
    except subprocess.TimeoutExpired:
        scores["tests_pass"] = False
        scores["pytest_output"] = "TIMEOUT"
    
    # Overall score (0-100)
    weights = {
        "file_created": 20,
        "uses_pytest": 10,
        "function_coverage": 30,
        "edge_cases": 20,
        "tests_pass": 20,
    }
    total = sum(weights[k] * (v if isinstance(v, bool) else v) for k, v in scores.items() if k in weights)
    scores["total"] = round(total)
    
    return scores


async def run_all_evals(system_prompt_override=None) -> dict:
    """Run all eval cases and return aggregate results."""
    
    print("=" * 60)
    print("🧪 Running Eval Harness")
    print("=" * 60)
    
    all_results = []
    
    for tc in TEST_CASES:
        print(f"\n📂 Test Case: {tc['name']}")
        print(f"   File: {tc['file']}")
        
        start = time.time()
        
        # Run the agent
        agent_result = await write_tests_for_file(tc["file"])
        
        elapsed = time.time() - start
        
        # Score the output
        scores = score_test_file(
            agent_result["test_file"],
            tc["file"],
            tc
        )
        
        result = {
            "name": tc["name"],
            "elapsed_seconds": round(elapsed, 1),
            "scores": scores,
        }
        all_results.append(result)
        
        # Print summary
        print(f"   ⏱  Time: {elapsed:.1f}s")
        print(f"   📊 Score: {scores['total']}/100")
        print(f"   ✅ Tests pass: {scores.get('tests_pass', False)}")
    
    # Aggregate
    avg_score = sum(r["scores"]["total"] for r in all_results) / len(all_results)
    pass_rate = sum(1 for r in all_results if r["scores"].get("tests_pass")) / len(all_results)
    
    summary = {
        "results": all_results,
        "avg_score": round(avg_score, 1),
        "pass_rate": round(pass_rate * 100, 1),
        "total_cases": len(TEST_CASES),
    }
    
    print("\n" + "=" * 60)
    print(f"📈 OVERALL: avg={avg_score:.1f}/100, pass_rate={pass_rate*100:.0f}%")
    print("=" * 60)
    
    return summary


if __name__ == "__main__":
    results = asyncio.run(run_all_evals())
    
    # Save results
    Path("results").mkdir(exist_ok=True)
    with open("results/eval_results.json", "w") as f:
        json.dump(results, f, indent=2)
    print("\n💾 Saved to results/eval_results.json")
```

---

### Step 4: Build the Optimizer (1-2 hours)

**File: `optimizer/optimize.py`**

This tries different system prompts and keeps the one that scores best.

```python
import asyncio
import json
from pathlib import Path
import sys
sys.path.append(str(Path(__file__).parent.parent))

from eval.run_evals import run_all_evals

# --- Candidate prompts to try ---
PROMPT_CANDIDATES = [
    {
        "name": "baseline",
        "prompt": """You are a Python test writer. Write pytest tests for the given file.
Run them and fix failures until all pass.""",
    },
    {
        "name": "detailed",
        "prompt": """You are an expert Python test writer specializing in pytest.
Given a source file, your workflow is:
1. Read and fully understand the source file
2. Write tests covering: happy path, edge cases, error conditions
3. Use pytest.raises() for exception testing
4. Run: pytest <test_file>.py -v
5. Analyze failures carefully
6. Fix tests and re-run until ALL pass
7. Aim for 80%+ line coverage""",
    },
    {
        "name": "structured_thinking",
        "prompt": """You are an expert Python test writer. Follow this EXACT process:

STEP 1 - ANALYZE: Read the source file. List every function and what it does.
STEP 2 - PLAN: For each function, plan tests for:
  - Normal inputs
  - Boundary values (0, empty, very large)
  - Invalid inputs that should raise errors
STEP 3 - WRITE: Write all tests in test_<filename>.py using pytest
STEP 4 - RUN: Execute with: python -m pytest test_<filename>.py -v
STEP 5 - FIX: If any tests fail, diagnose and fix them
STEP 6 - VERIFY: Run again until exit code is 0

Do not stop until all tests pass.""",
    },
    {
        "name": "terse",
        "prompt": "Write pytest tests. Run them. Fix failures. All tests must pass.",
    },
]


async def run_optimization():
    """Try all candidate prompts and find the best one."""
    
    print("=" * 60)
    print("⚡ Optimizer: Finding Best System Prompt")
    print("=" * 60)
    
    results = {}
    
    for candidate in PROMPT_CANDIDATES:
        print(f"\n🔬 Testing prompt: '{candidate['name']}'")
        
        # Monkey-patch the system prompt in the agent module
        import agent.test_writer as tw
        original_prompt = tw.SYSTEM_PROMPT
        tw.SYSTEM_PROMPT = candidate["prompt"]
        
        try:
            eval_result = await run_all_evals()
            results[candidate["name"]] = {
                "prompt": candidate["prompt"],
                "avg_score": eval_result["avg_score"],
                "pass_rate": eval_result["pass_rate"],
            }
        finally:
            tw.SYSTEM_PROMPT = original_prompt  # always restore
        
        print(f"   Score: {results[candidate['name']]['avg_score']}/100")
    
    # Find best
    best_name = max(results, key=lambda k: results[k]["avg_score"])
    best = results[best_name]
    baseline = results["baseline"]
    
    print("\n" + "=" * 60)
    print("🏆 OPTIMIZATION RESULTS")
    print("=" * 60)
    print(f"Baseline score:   {baseline['avg_score']}/100")
    print(f"Best prompt:      '{best_name}'")
    print(f"Best score:       {best['avg_score']}/100")
    improvement = best['avg_score'] - baseline['avg_score']
    print(f"Improvement:      +{improvement:.1f} points")
    print("=" * 60)
    
    # Save
    Path("results").mkdir(exist_ok=True)
    output = {
        "all_results": results,
        "best_prompt_name": best_name,
        "best_prompt_text": best["prompt"],
        "baseline_score": baseline["avg_score"],
        "best_score": best["avg_score"],
        "improvement": improvement,
    }
    with open("results/optimization_results.json", "w") as f:
        json.dump(output, f, indent=2)
    
    print("\n💾 Saved to results/optimization_results.json")
    print(f"\n✅ Use prompt: '{best_name}' in production")
    
    return output


if __name__ == "__main__":
    asyncio.run(run_optimization())
```

---

### Step 5: Write requirements.txt

```
claude-agent-sdk
pytest
python-dotenv
```

---

### Step 6: Write the README.md

Your README is part of the grade. Here's a template:

```markdown
# Test Writer Agent

An AI agent that reads Python source files and autonomously writes,
runs, and fixes pytest tests until they all pass.

## Setup

```bash
pip install -r requirements.txt
export ANTHROPIC_API_KEY=your-key
```

## Run the Agent

```bash
python agent/test_writer.py eval/test_cases/calculator.py
```

## Run Evals

```bash
python eval/run_evals.py
```

## Run Optimizer

```bash
python optimizer/optimize.py
```

## Results

| Prompt     | Avg Score | Pass Rate |
|------------|-----------|-----------|
| Baseline   | 62/100    | 33%       |
| Detailed   | 81/100    | 67%       |
| Structured | 89/100    | 100%      |
```

---

## PART 6 — What Makes a "Non-Trivial" Agent?

The assignment says "a non-trivial agent." This means your agent must:

| Requirement | How You Meet It |
|---|---|
| Uses tools | ✅ Uses `Read`, `Write`, `Edit`, `Bash` |
| Multi-step reasoning | ✅ Read → Plan → Write → Run → Fix loop |
| Clear purpose | ✅ Writes tests that pass |
| Not just one API call | ✅ Agent loops until tests pass |
| Uses the Agent SDK | ✅ Uses `claude_agent_sdk.query()` |

---

## PART 7 — Running Order & Timeline

| Day | Task | Time |
|---|---|---|
| Day 1 | Setup env, install SDK, confirm hello-world works | 1h |
| Day 1 | Create 3 sample source files in `eval/test_cases/` | 30m |
| Day 2 | Build `agent/test_writer.py` and run manually on 1 file | 2h |
| Day 2 | Build `eval/run_evals.py` and confirm scoring works | 2h |
| Day 3 | Build `optimizer/optimize.py` | 1.5h |
| Day 3 | Run full optimizer, save before/after JSON results | 1h |
| Day 4 | Write README, record demo video, push to GitHub | 1.5h |

**Total: ~9-10 hours spread over a few days**

---

## PART 8 — Cost Estimate

Using **claude-haiku** for evals and optimizer (cheaper):

```python
# In ClaudeAgentOptions, add:
options=ClaudeAgentOptions(
    model="claude-haiku-4-5",  # cheap model for evals
    allowed_tools=["Read", "Write", "Edit", "Bash"],
)
```

| Run | Model | Approx Cost |
|---|---|---|
| Single agent run | Haiku | ~$0.01 |
| Full eval (3 cases) | Haiku | ~$0.05 |
| Optimizer (4 prompts × 3 cases) | Haiku | ~$0.20 |
| **Total** | | **~$0.30** |

Your free credits will easily cover this.

---

## PART 9 — Common Mistakes to Avoid

❌ **Using raw API instead of Agent SDK**
The key check: your code must use `from claude_agent_sdk import query`. If you're using `client.messages.create()` in a loop, that's the raw API — disqualified.

❌ **Agent that only runs once**
The whole point is the agent loops until done. Make sure the prompt tells it to "keep going until all tests pass."

❌ **Eval that just checks if a file exists**
Score on real outcomes: do the tests actually pass? Use `subprocess.run(["pytest", ...])`.

❌ **Optimizer that doesn't show improvement**
Pick clearly different prompts (terse vs. detailed vs. structured). The difference in scores is what makes it convincing.

❌ **No README**
The README is explicitly part of the rubric. Spend real time on it.

---

## PART 10 — Demo Video Tips

Record ~3-5 minutes showing:
1. Terminal: Run the agent on one file → show it reading, writing, running tests
2. Terminal: Run evals → show the scores per case
3. Terminal: Run optimizer → show before/after improvement
4. Optional: Open the generated test file in editor to show quality

Use [Loom](https://loom.com) (free) for easy screen recording + share link.

---

## Summary Checklist

- [ ] `claude-agent-sdk` installed and working
- [ ] `agent/test_writer.py` — runs agent, uses SDK
- [ ] `eval/test_cases/` — 3+ Python source files
- [ ] `eval/run_evals.py` — scores agent on each case
- [ ] `optimizer/optimize.py` — tries prompts, finds best
- [ ] `results/` — JSON files with before/after scores
- [ ] `README.md` — explains setup, usage, results
- [ ] Pushed to public GitHub repo
- [ ] Demo video recorded
- [ ] Email sent to talent@proptimiseai.com by June 14, 2026
