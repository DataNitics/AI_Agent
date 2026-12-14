# Campus Event Helper

A beginner-friendly, tool-calling AI agent that searches public campus events and saves a shortlist with a **human approval gate** and **runaway limits**.

It runs completely offline using a mock model and mock event data, so anyone can clone, test, and inspect the full agent loop without installing packages or paying for API keys.

---

## Setup

You can run this project with **Python 3.10+** *or* **Node.js 18+** — no package installs or `.env` files are needed for the offline demo.

1. Clone or open the repo folder:
   ```powershell
   git clone <your-repo-url>
   cd AI_Agent
   ```
2. Check your runtime:
   ```powershell
   python --version   # Python 3.10+
   node --version     # Node.js 18+
   ```

---

## How to use

### Python (LangGraph + plain Python)
Install the LangGraph dependency (one package):
```powershell
pip install -r requirements.txt

# Run the LangGraph StateGraph agent
python langgraph_agent.py

# Or run a request directly
python langgraph_agent.py "Find AI events in Pune on 2026-09-22"

# Run the LangGraph tests
python -m unittest tests/test_langgraph_agent.py -v
```

You can also run the zero-dependency stdlib version:
```powershell
# Interactive mode (press Enter for default demo)
python agent_loop.py

# Pass a request directly
python agent_loop.py "Find AI events in Pune on 2026-09-22"

# Run the tests
python -m unittest tests/test_runaway.py -v
```

### Node.js (no npm install needed)
```powershell
# Interactive mode
npm start

# Pass a request directly
node agent-loop.js "Find open source events in Bengaluru on 2026-09-21"

# One-command demo
npm run demo

# Run the runaway-guard tests
npm test
```

Both versions share the same [tools/tool_schemas.json](tools/tool_schemas.json), safety policy, approval gate, and runaway limits:
- Safe read-only searches run automatically.
- Before any write action (`save_event_shortlist`), the agent pauses and shows the tool name, arguments, and reason.
- Type `approve` (or `y`) to save the shortlist, or `reject` (or `n`) to cancel safely.

---

## Sample events available offline

| Topic | City | Date | Event |
| --- | --- | --- | --- |
| `AI` | `Bengaluru` | `2026-09-21` | AI Project Clinic (Auditorium B) |
| `open source` | `Bengaluru` | `2026-09-21` | Web Dev Sprint (Innovation Lab 2) |
| `AI` | `Pune` | `2026-09-22` | AI Prompting Jam (Seminar Hall 1) |

---

## Safety features

- **Tool schemas:** [tools/tool_schemas.json](tools/tool_schemas.json)
- **Call-result loop:** [agent-loop.js](agent-loop.js) (`runAgent`)
- **Approval gate:** [agent-loop.js](agent-loop.js) (`TOOL_POLICY`, `askForApproval`, `executeToolCall`)
- **Hard limits:** [agent-loop.js](agent-loop.js) (`DEFAULT_LIMITS`, `checkBudget`)
- **Runaway tests:** [tests/runaway-test.js](tests/runaway-test.js)

### Tool safety policy

| Tool | Policy | Why |
| --- | --- | --- |
| `search_campus_events` | `safe` | Read-only search over public event data. Cannot change state. |
| `get_event_details` | `safe` | Read-only lookup for rules, fee, and deadline. Cannot change state. |
| `save_event_shortlist` | `approval_required` | Write action that saves a shortlist. A human must review the arguments before it runs. |
| `send_message` | `disabled` | External communication cannot be undone; blocked in this version. |
| `make_payment` | `disabled` | Financial action is too risky for an unverified agent; blocked in this version. |
| `update_database` | `disabled` | Broad database mutation is out of scope; blocked in this version. |

### Default limits

| Limit | Default | Stop reason |
| --- | --- | --- |
| `maxTurns` | `8` | `max_turns` |
| `maxToolCalls` | `12` | `max_tool_calls` |
| `maxCallsPerTool` | `4` | `max_calls_per_tool` |
| `maxMs` | `30000` (30s) | `timeout` |
| `maxFailures` | `2` | `too_many_failures` |
| `maxConcurrency` | `1` | Bounds parallel tool execution per turn |

---

## When I would replace this with a script

I would use a plain script for fixed, deterministic jobs: nightly import and validation of public campus events, or scheduled CSV exports of saved shortlists. I use an agent only when student requests are vague or when the next tool call depends on prior tool results. See [docs/agent-vs-script.txt](docs/agent-vs-script.txt) for the full note.

---

## Files

- [langgraph_agent.py](langgraph_agent.py) — LangGraph `StateGraph` agent loop using `TOOL_POLICY`, approval gate, and `DEFAULT_LIMITS`.
- [agent_loop.py](agent_loop.py) — plain Python interactive CLI, call-result loop, approval gate, and runaway limits.
- [agent-loop.js](agent-loop.js) — Node.js interactive CLI, call-result loop, approval gate, and runaway limits.
- [tools/tool_schemas.json](tools/tool_schemas.json) — shared JSON schemas with `risk`, `policy`, `input_schema`, `output_schema`, and `example_call`.
- [tests/test_langgraph_agent.py](tests/test_langgraph_agent.py) — Python tests for the LangGraph `StateGraph` agent.
- [tests/test_runaway.py](tests/test_runaway.py) — Python unit tests (runaway guards, approval/rejection, disabled tool).
- [tests/runaway-test.js](tests/runaway-test.js) — Node.js tests verifying all runaway stop reasons.
- [requirements.txt](requirements.txt) — Python dependencies (`langgraph>=0.2.0`).
- [package.json](package.json) — convenient `npm start`, `npm run demo`, and `npm test` scripts.
- [docs/agent-tools.md](docs/agent-tools.md) — initial tool plan and scope boundary.
- [docs/agent-vs-script.txt](docs/agent-vs-script.txt) — agent vs script decision note.

## Connecting a real LLM later

This demo uses a mock `callModel()` function in [agent-loop.js](agent-loop.js) so it works out of the box without API keys. To connect a live model (such as Gemini or OpenAI), replace `callModel()` with your SDK call and pass `tools/tool_schemas.json` to the model.
