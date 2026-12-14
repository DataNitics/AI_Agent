# Campus Event Helper

A beginner-friendly, tool-calling AI agent that searches public campus events and saves a shortlist with a **human approval gate** and **runaway limits**.

It runs completely offline using a mock model and mock event data, so anyone can clone, test, and inspect the full agent loop without installing packages or paying for API keys.

---

## Setup

**Requirements:** [Node.js 18 or newer](https://nodejs.org/) (check with `node --version`).

No `npm install` or `.env` file is needed.

1. Clone or open the repo folder:
   ```powershell
   git clone <your-repo-url>
   cd AI_Agent
   ```
2. Verify Node.js is installed:
   ```powershell
   node --version
   ```

---

## How to use

### 1. Interactive mode (easiest)
```powershell
npm start
```
*(or `node agent-loop.js`)*

- Type a request (for example: `Find AI events in Pune on 2026-09-22`) or press **Enter** to run the default demo.
- Safe read-only searches run automatically.
- Before any write action (`save_event_shortlist`), the agent pauses and shows you:
  - The tool name
  - The exact arguments
  - Why it wants to call the tool
- Type `approve` (or `y`) to save the shortlist, or `reject` (or `n`) to cancel safely.

### 2. Pass a request directly
```powershell
node agent-loop.js "Find open source events in Bengaluru on 2026-09-21"
```

### 3. Run the one-command demo
```powershell
npm run demo
```

### 4. Run the runaway-guard tests
```powershell
npm test
```
*(or `node tests/runaway-test.js`)*

This checks that looping prompts stop safely on `max_turns`, `max_tool_calls`, `max_calls_per_tool`, `too_many_failures`, and `timeout`.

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

- [package.json](package.json) — convenient `npm start`, `npm run demo`, and `npm test` scripts.
- [docs/agent-tools.md](docs/agent-tools.md) — initial tool plan and scope boundary.
- [docs/agent-vs-script.txt](docs/agent-vs-script.txt) — agent vs script decision note.
- [tools/tool_schemas.json](tools/tool_schemas.json) — JSON schemas with `risk`, `policy`, `input_schema`, `output_schema`, and `example_call`.
- [agent-loop.js](agent-loop.js) — interactive CLI, call-result loop, approval gate, and runaway limits.
- [tests/runaway-test.js](tests/runaway-test.js) — tests verifying all runaway stop reasons.

## Connecting a real LLM later

This demo uses a mock `callModel()` function in [agent-loop.js](agent-loop.js) so it works out of the box without API keys. To connect a live model (such as Gemini or OpenAI), replace `callModel()` with your SDK call and pass `tools/tool_schemas.json` to the model.
