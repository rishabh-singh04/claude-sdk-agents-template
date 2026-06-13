<h1 align="center">🤖 Test Writer Agent with Claude Agent SDK</h1>

<p align="center">
  <b>An autonomous AI agent built on the Claude Agent SDK that reads a Python source file, plans and writes comprehensive pytest test cases, executes them, detects and patches test failures, and iterates until 100% of the tests pass.</b>
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Python-3.10+-3776AB?style=for-the-badge&logo=python&logoColor=white" />
  <img src="https://img.shields.io/badge/Claude_Agent_SDK-0.1.0+-D97757?style=for-the-badge&logo=anthropic&logoColor=white" />
  <img src="https://img.shields.io/badge/Anthropic-0.18.0+-191919?style=for-the-badge&logo=anthropic&logoColor=white" />
  <img src="https://img.shields.io/badge/Pydantic-2.0.0+-E92063?style=for-the-badge&logo=pydantic&logoColor=white" />
  <img src="https://img.shields.io/badge/Pytest-7.0.0+-0A9EDC?style=for-the-badge&logo=pytest&logoColor=white" />
  <img src="https://img.shields.io/badge/Pytest--Cov-4.0.0+-0A9EDC?style=for-the-badge&logo=pytest&logoColor=white" />
  <img src="https://img.shields.io/badge/Rich-13.0.0+-FAB387?style=for-the-badge&logo=python&logoColor=white" />
  <img src="https://img.shields.io/badge/Loguru-0.7.0+-41B883?style=for-the-badge&logo=python&logoColor=white" />
  <img src="https://img.shields.io/badge/Pydantic_Settings-2.0.0+-E92063?style=for-the-badge&logo=pydantic&logoColor=white" />
</p>

---

## 🗺️ System Architecture

The project is structured according to the architectural layout described in [AGENT_ARCHITECTURE.md](file:///c:/Users/Acer/Desktop/assessment/AGENT_ARCHITECTURE.md):

```
User (CLI/main.py)
      │
      ▼
  Conversation Layer         ← Turn/history management, budget-based context window
      │
      ▼
  Orchestrator               ← Binds conversation context and queries Claude Agent SDK
      │
      ├──▶ Tool Registry    ← Pluggable registry pattern (read, write, bash, edit)
      │
      ▼
  Memory Layer               ← Managers working memory, session facts, and cached tool results
      │
  Eval Harness               ← Model-agnostic black-box testing framework (scores 0-100)
      │
  Optimizer                  ← Evaluates system prompts to select the highest-performing variant
```

### Core Components

1. **Orchestrator & Conversation (`src/core/`):** Orchestrator (`orchestrator.py`) handles the primary agent execution flow and communicates with the `claude-agent-sdk`. The Conversation layer (`conversation.py`) manages a token-budgeted sliding message history to keep context clean and avoid exceeding limits.
2. **Tool Registry (`src/tools/`):** A centralized `ToolRegistry` (`registry.py`) where tools dynamically register. Includes `read_file`, `write_file`, `edit_file`, `run_bash` (to run pytest), and `task_status`.
3. **Memory Manager (`src/memory/`):** Manages Working Memory (current file & status), Session Memory (sliding facts history), and a Tool Result Cache with dynamic TTLs and custom regex compression for pytest results and stack traces.
4. **Evaluation Harness (`src/eval/`):** A complete, independent evaluation pipeline (`evaluator.py`) that scores agent test generation runs against sample code (`Calculator`, `String Utils`, `Data Processor`) using 5 composite metrics:
   - File Creation (20%)
   - Syntax Validity (15%)
   - Function Coverage (25%)
   - Edge-Case Coverage (20%)
   - Passing Tests (20%)
5. **Prompt Optimizer (`src/optimizer/`):** Sweeps through prompt candidates (e.g., detailed vs. structured thinking vs. baseline) to evaluate their scores on the eval harness, saving the winner to `results/optimization_results.json`.

---

## 📁 Directory Structure

```
assessment/
├── src/
│   ├── agent/               # BaseAgent and TestWriterAgent
│   ├── core/                # Orchestrator, Conversation history, and Settings
│   ├── data/samples/        # Target Python files to generate tests for
│   ├── eval/                # Evaluator, test cases, and custom metrics
│   ├── memory/              # Memory Manager (working, session, tool cache)
│   ├── optimizer/           # Prompt optimizer sweep
│   ├── prompts/             # Active system prompt markdown file
│   ├── tools/               # Tool base class, registry, and concrete tools
│   └── utils/               # Loguru UTF-8 logger configuration
├── main.py                  # CLI entrypoint
├── pyproject.toml           # Project metadata and dependencies (managed via UV)
├── requirements.txt         # Pip-fallback dependencies
├── .env                     # Environment variables (ANTHROPIC_API_KEY)
└── README.md                # Documentation (this file)
```

---

## ⚡ Setup & Installation

This project uses `uv` for lightning-fast, reproducible dependency management and environment locking.

### Prerequisite

1. Ensure **Python 3.10+** is installed.
2. Install `uv` if you haven't already:
   ```bash
   pip install uv
   ```
3. Set your Anthropic API Key in `.env`:
   ```bash
   # Create or edit .env in the root directory
   ANTHROPIC_API_KEY=your-api-key-here
   ```

### Environment Initialization

Sync dependencies and build the lockfile:
```bash
uv lock
uv sync
```

---

## 🚀 Usage

Use `uv run python main.py` to trigger the CLI commands:

### 1. Run the Agent on a Specific File
Generate tests for any Python file:
```bash
uv run python main.py src/data/samples/calculator.py
```

### 2. Run the Evaluation Harness
Run the black-box evaluation harness over all target test cases and output a summary score to `results/eval_results.json`:
```bash
uv run python main.py --eval
```

### 3. Run the Prompt Optimizer
Run the evaluation harness iteratively over multiple prompt variants to identify the best performing system prompt, saving the outcome to `results/optimization_results.json`:
```bash
uv run python main.py --optimize
```
