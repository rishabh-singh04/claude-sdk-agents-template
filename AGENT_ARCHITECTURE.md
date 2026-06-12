# Test Writer Agent — Architecture & Strategy Document

> **Purpose:** A code-ready architectural plan. No implementation code — only decisions, strategies, and reasoning. Engineers can translate each section directly into code.

---

## 0. Core Philosophy

**One rule above all:** Every design decision is justified by one of three questions:
1. Does this reduce token usage?
2. Does this make a future feature plug in without touching existing code?
3. Does this keep the system understandable in under 5 minutes?

If the answer to all three is no — the thing should not exist.

---

## 1. High-Level System Map

```
User (CLI/stdin)
      │
      ▼
 Conversation Layer          ← streaming, turn management, history window
      │
      ▼
 Orchestrator                ← decides which tool(s) to call for this turn
      │
      ├──▶ Tool Registry     ← all tools live here, registered by name
      │         │
      │    [TestWriterTool, BashTool, ReadTool, WriteTool, ...]
      │
      ▼
 Memory Layer                ← context store, auto-evicts stale entries
      │
      ├── Working Memory     (current task, file being worked on)
      ├── Session Memory     (this conversation's key facts)
      └── Tool Result Cache  (recent tool outputs, TTL-based)
      │
      ▼
 Eval Harness                ← scores any agent run, model-agnostic
      │
      ▼
 Optimizer                   ← uses eval scores to improve prompts/config
```

Each layer is independently replaceable. The Orchestrator does not know about memory internals. The Eval Harness does not know about the Orchestrator.

---

## 2. Folder Structure (Prototype-First, Feature-Ready)

```
agent/
│
├── core/
│   ├── orchestrator.py        ← the brain: routes turns to tools
│   ├── conversation.py        ← streaming turn loop, history window
│   └── config.py              ← all tunables in one place (model, limits, TTLs)
│
├── tools/
│   ├── registry.py            ← Tool base class + registration map
│   ├── test_writer.py         ← CURRENT: the test-writing tool
│   └── __init__.py            ← only imports tools that are enabled in config
│
├── memory/
│   ├── manager.py             ← single entry point for all memory ops
│   ├── working.py             ← current task state (ephemeral)
│   ├── session.py             ← per-conversation facts (sliding window)
│   └── cache.py               ← tool result cache (TTL eviction)
│
├── eval/
│   ├── harness.py             ← runs test cases, returns structured scores
│   ├── metrics.py             ← scoring functions, model-agnostic
│   └── cases/                 ← input files for evals
│
├── optimizer/
│   └── runner.py              ← tries config variants, picks winner by eval score
│
└── main.py                    ← entry point, wires everything together
```

**Why this structure:**
- New tools drop into `tools/` with zero changes elsewhere
- Memory strategies swap by changing `manager.py` delegation
- Evals run independently of the agent with `python -m eval.harness`

---

## 3. Conversation Layer Strategy

### What It Does
Manages the streaming turn loop between user and agent. Owns the history window — nothing outside this layer decides what goes into context.

### History Window (Token Budget Approach)
Rather than a fixed message count, the window is governed by a **token budget**:

- A maximum token budget is set (e.g. 4,000 tokens for context)
- Before each API call, history is serialized and token-counted
- If it exceeds budget, oldest non-system messages are dropped first
- The system prompt and the current user turn are always kept
- Tool result messages are compressed before older user/assistant turns are dropped

This means the window self-adjusts to content density — a conversation about small functions keeps more turns; one about large files naturally keeps fewer.

### What Gets Streamed
Every assistant token streams to stdout as it arrives. The user sees the agent "thinking" in real time. Tool call invocations are also streamed as one-line status lines (e.g. `[running pytest...]`), not full JSON blobs.

### Turn Structure
Each turn is:
1. User input captured (or piped from CLI)
2. Memory layer asked for current context summary (not raw history)
3. That summary + recent history + user input assembled into prompt
4. API call made with streaming
5. Response streamed to user
6. Tool calls extracted and dispatched to Tool Registry
7. Tool results stored in memory cache
8. Turn appended to session memory

---

## 4. Tool Registry Strategy

### Design Principle: Registry Pattern
Tools are not hardcoded. They register themselves by name with the registry at import time. The Orchestrator asks the registry for available tools — it never imports tool modules directly.

### Tool Contract
Every tool exposes exactly three things:
- **Name** — a short string identifier (e.g. `"run_tests"`)
- **Description** — one sentence Claude can use to decide when to call it (token-efficient)
- **Execute** — an async function that takes structured input and returns structured output

That is the entire interface. Adding a new tool means creating one file and registering it. No other file changes.

### Tool Descriptions Are Prompts — Treat Them That Way
Tool descriptions fed to Claude should be compressed. Aim for under 15 words per description. The goal is for Claude to route correctly with minimal token cost. Verbose descriptions are wasted tokens on every call.

### Current Tools (Test Writer Agent)

| Tool Name | Purpose | Enabled Now |
|---|---|---|
| `read_file` | Read source file content | ✅ |
| `write_file` | Write generated test file | ✅ |
| `run_bash` | Run pytest, capture result | ✅ |
| `edit_file` | Patch specific lines in test file | ✅ |
| `task_status` | Report current subtask state to memory | ✅ |

### Future Tools (Drop-In, No Refactoring)

| Tool Name | Purpose | Enabled Now |
|---|---|---|
| `web_search` | Fetch docs/examples for unfamiliar APIs | ❌ |
| `read_directory` | Understand repo structure | ❌ |
| `git_diff` | Review changes before committing | ❌ |
| `lint_file` | Run ruff/flake8 on generated code | ❌ |
| `explain_code` | Summarize what a module does | ❌ |

Enabling any future tool is one line in `config.py` — `ENABLED_TOOLS = ["read_file", "write_file", "web_search"]`.

---

## 5. Memory Layer Strategy

### Core Insight
Memory is not a database. It is a **context budget allocation system**. The only question memory answers is: *"Given the current turn, what context does Claude need to do its job with the fewest tokens?"*

### Three Memory Tiers

#### Tier 1 — Working Memory (Ephemeral, Per-Task)
- **What it holds:** The currently active task. Which file is being worked on, what subtask is in progress (read → write → run → fix), last tool output summary.
- **Lifetime:** Exists only while a task is active. Wiped when task completes or user starts a new one.
- **Token footprint:** Always under 200 tokens. It is a flat key-value store, not a conversation log.
- **Why it exists:** So Claude knows mid-task where it is without re-reading the full history.

#### Tier 2 — Session Memory (Sliding Window, Per-Conversation)
- **What it holds:** Key facts from this conversation — files mentioned, outcomes of completed tasks, user preferences stated explicitly.
- **Lifetime:** Lives for the duration of one terminal session. Not persisted to disk.
- **Eviction rule:** When the session buffer hits its token limit, entries are scored by recency × relevance. Lowest-scoring entry is dropped. Recency is simple (timestamp). Relevance is a keyword match against the current user message — if an entry mentions a file that's no longer being discussed, it scores lower.
- **Token footprint:** Capped at 500 tokens. Injected as a brief bullet list above the user message.
- **Why it exists:** So the user doesn't have to re-explain context ("we're working on calculator.py") across turns.

#### Tier 3 — Tool Result Cache (TTL-Based, Auto-Evicting)
- **What it holds:** Recent tool outputs — last pytest run result, last file read content.
- **Lifetime:** Each entry has a TTL (time-to-live). File reads: 60 seconds (file may change). Bash results: 30 seconds (state changes after edits).
- **Eviction rule:** Entries expire automatically. No manual cleanup needed.
- **Token footprint:** Tool results are stored compressed — only the first 300 chars + a structured summary (pass/fail count, error line). Full output is not fed to Claude — only the summary is.
- **Why it exists:** If Claude calls `read_file` on the same file twice in one task, the second call hits cache and costs zero tokens for retrieval.

### What Memory Never Does
- Never stores raw conversation transcripts
- Never persists to disk (for this prototype — a later feature flag enables it)
- Never holds more than one version of the same key (last-write-wins)
- Never grows unbounded — every tier has a hard size cap

### Memory Manager Interface (Single Entry Point)
All memory operations go through one object — `MemoryManager`. Its only public methods are:

- `get_context_for_turn()` → returns a single compact string injected into the prompt
- `store_task_state(key, value)` → writes to working memory
- `store_session_fact(fact_string)` → writes to session memory
- `store_tool_result(tool_name, compressed_result)` → writes to cache with TTL
- `clear_task()` → wipes working memory on task completion

No layer outside `memory/` calls individual tier modules directly. This means the internal structure of memory can change completely without touching the orchestrator or tools.

---

## 6. Orchestrator Strategy

### What It Does
The Orchestrator receives a user turn + memory context and produces the next agent action. It decides whether to call a tool, stream a response, or ask the user for clarification.

### Decision Flow Per Turn

```
Receive (user_message + memory_context)
        │
        ▼
Assemble prompt = [system_prompt] + [memory_context] + [recent_history] + [user_message]
        │
        ▼
Call Claude with streaming + tool definitions
        │
        ├── Claude returns text → stream to user, store turn in session memory
        │
        └── Claude calls tool →
                │
                ├── Dispatch to Tool Registry
                ├── Get result
                ├── Compress result → store in cache
                ├── Feed compressed result back to Claude (not full output)
                └── Continue streaming
```

### System Prompt Engineering (Token-First)

The system prompt is the most re-used set of tokens in the whole system — it's sent on every call. It must be ruthlessly compressed.

**What the system prompt contains:**
- Agent role (1 sentence)
- Current active tool set (names + descriptions only, not schemas)
- Behavioral rules (numbered, no prose)
- Output format instructions

**What the system prompt never contains:**
- Examples (moved to few-shot injection only when scores are low)
- Explanations of why rules exist
- Anything that could be inferred from tool descriptions

### Prompt Assembly Order
1. System prompt (static, compressed)
2. Memory context (dynamic, from MemoryManager — max 700 tokens)
3. Recent history (dynamic, from Conversation layer — token-budgeted)
4. Current user message

This order is intentional. System prompt is cached by the API (prompt caching). Memory and history sit in the uncached zone. User message is last.

---

## 7. Streaming Strategy

### Principle: Stream Everything, Buffer Nothing for Display
The user should see tokens arriving as they're generated. Never wait for a complete response before showing output.

### Tool Call Display
When a tool call is detected mid-stream:
- Pause text streaming
- Print a single status line: `▶ running pytest on test_calculator.py...`
- Execute the tool
- On completion, print: `✓ 3 passed, 1 failed`
- Resume streaming Claude's interpretation of the result

The user always knows what the agent is doing. There is no silent processing.

### Error Streaming
If a tool fails, the error is surfaced immediately in the stream — not swallowed and retried silently. Claude sees the error and decides whether to retry, fix, or ask the user.

---

## 8. Eval Harness Strategy

### Design Principle: Evals Are Separate From the Agent
The harness calls the agent as a black box. It does not import agent internals. It gives the agent a task and scores the output.

### What Gets Measured (Five Metrics)

| Metric | What It Checks | Weight |
|---|---|---|
| **File Created** | Did a test file appear at the expected path? | 20% |
| **Syntax Valid** | Does the test file parse without errors? | 15% |
| **Function Coverage** | What % of source functions have at least one test? | 25% |
| **Edge Case Coverage** | Are exceptions/boundary values tested? | 20% |
| **Tests Pass** | Does `pytest` exit with code 0? | 20% |

### Scoring Output Format
Each eval run produces a structured score object per test case, plus an aggregate. The aggregate is a single number (0–100). This number is what the optimizer uses. No human interpretation needed.

### Test Case Design
Each test case is a plain Python source file with a metadata sidecar:
- Source file to test
- List of functions that must be tested
- Whether edge cases are required
- Expected pytest exit code

New test cases are files dropped into `eval/cases/`. No code changes.

### Running Evals Cheaply
Evals use the cheapest capable model (Haiku). The system prompt for eval runs is the same as the agent — only the model changes. This is a one-line config change.

---

## 9. Optimizer Strategy

### What the Optimizer Tries to Improve
Only things that can be changed without code changes:
- System prompt text
- Memory context format (bullet list vs. paragraph vs. key:value)
- Tool description wording
- History window size

### Optimization Loop

```
Define N candidate variants (start with 3–4)
         │
         For each variant:
         ├── Set config to this variant
         ├── Run eval harness (all test cases)
         └── Record aggregate score
         │
         ▼
Pick variant with highest score
         │
         ▼
Write winner to config file
         │
         ▼
Save before/after scores to results/
```

### Variant Generation Strategy
For the prototype, variants are human-written (different prompt phrasings). The optimizer picks among them — it does not generate new ones automatically. This is intentional: auto-generation requires more token spend and is a later feature.

### Stopping Condition
The optimizer stops after one full pass through all variants. It does not iterate endlessly. The winner is used until the next manual optimizer run. This bounds cost.

---

## 10. Configuration Strategy

All tunables live in one file: `core/config.py`. It is the only file a non-engineer needs to understand to change behavior.

### What Lives in Config

| Setting | Purpose | Default |
|---|---|---|
| `MODEL_AGENT` | Model for agent turns | claude-sonnet-4-6 |
| `MODEL_EVAL` | Model for eval runs | claude-haiku-4-5 |
| `ENABLED_TOOLS` | List of active tool names | ["read_file", "write_file", "run_bash", "edit_file"] |
| `HISTORY_TOKEN_BUDGET` | Max tokens for history in context | 4000 |
| `SESSION_MEMORY_LIMIT` | Max tokens for session memory | 500 |
| `WORKING_MEMORY_LIMIT` | Max tokens for task state | 200 |
| `TOOL_CACHE_TTL_FILE` | Seconds before file cache expires | 60 |
| `TOOL_CACHE_TTL_BASH` | Seconds before bash result expires | 30 |
| `STREAM_ENABLED` | Toggle streaming on/off | True |
| `SYSTEM_PROMPT_FILE` | Path to active system prompt | prompts/agent_v1.md |

### Why Prompts Are Files, Not Strings
System prompts live in `prompts/` as plain text files. The optimizer can swap them by changing `SYSTEM_PROMPT_FILE`. Version control tracks prompt history. Engineers and non-engineers can edit prompts without touching Python.

---

## 11. Token Efficiency Summary

Every design decision that saves tokens:

| Decision | Tokens Saved Per Turn |
|---|---|
| Tool descriptions capped at 15 words | ~50–100 per tool |
| Working memory capped at 200 tokens | Baseline cap |
| Session memory injected as bullets, not prose | ~100–200 vs. narrative |
| Tool results compressed before feeding back | ~500–2000 (raw pytest output vs. summary) |
| History governed by budget, not message count | Scales with content |
| System prompt in prompt cache zone | ~300–800 (cache hit) |
| Eval runs use Haiku not Sonnet | ~10× cost reduction |

---

## 12. Future Feature Integration Points

This is what "easily integratable" means in practice:

| Future Feature | Where It Plugs In | What Changes |
|---|---|---|
| Web search tool | New file in `tools/`, add name to config | Nothing else |
| Persistent memory (disk) | Add persistence to `memory/session.py` | Memory internals only |
| Multi-file analysis | New tool + new eval test cases | No orchestrator change |
| Slack/API interface | New `main_api.py` entry point | Conversation layer reused |
| Auto-prompt generation | Extend `optimizer/runner.py` | Harness unchanged |
| User feedback loop | Add `store_session_fact()` calls in conversation | Memory internals only |
| Cost tracking | Add token counter wrapper around API calls | One wrapper, system-wide |

---

## 13. Build Order (What to Build First)

Build in this sequence. Each step produces something testable before moving to the next.

```
Step 1 — Config + Tool Registry skeleton
         Testable: print list of registered tools

Step 2 — Tool implementations (read, write, bash, edit)
         Testable: call each tool in isolation, check output

Step 3 — Memory Manager (working + session + cache)
         Testable: store facts, check eviction fires at cap

Step 4 — Conversation Layer + streaming
         Testable: one turn, text streams to terminal

Step 5 — Orchestrator (wires everything together)
         Testable: full agent turn with tool call end-to-end

Step 6 — Eval Harness + test cases
         Testable: run harness, get score object back

Step 7 — Optimizer
         Testable: two prompt variants, picks higher scorer

Step 8 — README + demo
         Testable: someone else follows README and gets it running
```

Each step's output is the next step's dependency. Nothing is built speculatively.

---

## 14. What "Production-Ready Prototype" Means Here

This plan produces something that is:
- ✅ Runnable today with one command
- ✅ Measurably improvable via the optimizer
- ✅ Extendable with new tools in minutes
- ✅ Understandable by a new engineer in under 30 minutes
- ✅ Cost-efficient enough to run hundreds of eval cycles on free credits

It is not:
- ❌ Horizontally scalable (not needed yet)
- ❌ Multi-user (not needed yet)
- ❌ Persisted across restarts (not needed yet — flagged as future feature)

The moment any of these become needed, there is a clear, isolated place to add them.
