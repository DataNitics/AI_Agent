# Campus Event Helper

## What it does
Helps a student find public campus events by city, date, and topic, review event details, and save a shortlist. It uses a local mock model and mock event data so the full tool-calling loop, approval gate, and runaway limits can be run and reviewed without paid API keys.

## How to run
1. Requires Node.js 18+ (no `npm install` or environment variables needed for the offline demo).
2. Run the agent with the sample request:
   ```powershell
   node agent-loop.js
   ```
   When prompted for `save_event_shortlist`, type `approve` or `reject`.
3. Run the runaway-guard tests:
   ```powershell
   node tests/runaway-test.js
   ```

## Safety features
- **Tool schemas:** [tools/tool_schemas.json](tools/tool_schemas.json)
- **Call-result loop:** [agent-loop.js](agent-loop.js) (`runAgent`)
- **Approval gate:** [agent-loop.js](agent-loop.js) (`TOOL_POLICY`, `askForApproval`, `executeToolCall`) — prompts a human before running `save_event_shortlist` and blocks disabled tools immediately.
- **Hard limits:** [agent-loop.js](agent-loop.js) (`DEFAULT_LIMITS`, `checkBudget`) — enforces turns, total tool calls, per-tool calls, wall-clock timeout, repeated failures, and concurrency.
- **Runaway tests:** [tests/runaway-test.js](tests/runaway-test.js)
- Risky write actions are not executed without human approval.

## Tool safety policy

| Tool | Policy | Why |
| --- | --- | --- |
| `search_campus_events` | `safe` | Read-only search over public event data. Cannot change state. |
| `get_event_details` | `safe` | Read-only lookup for rules, fee, and deadline. Cannot change state. |
| `save_event_shortlist` | `approval_required` | Write action that saves a shortlist for a student. A human must review the tool name and arguments before it runs. |
| `send_message` | `disabled` | External communication cannot be undone; blocked in this version. |
| `make_payment` | `disabled` | Financial action is too risky for an unverified agent; blocked in this version. |
| `update_database` | `disabled` | Broad database mutation is out of scope; blocked in this version. |

## Default limits

| Limit | Default | Stop reason |
| --- | --- | --- |
| `maxTurns` | `8` | `max_turns` |
| `maxToolCalls` | `12` | `max_tool_calls` |
| `maxCallsPerTool` | `4` | `max_calls_per_tool` |
| `maxMs` | `30000` (30s) | `timeout` |
| `maxFailures` | `2` | `too_many_failures` |
| `maxConcurrency` | `1` | Bounds parallel tool execution per turn |

## When I would replace this with a script
I would use a plain script for fixed, deterministic jobs: nightly import and validation of public campus events, or scheduled CSV exports of saved shortlists. I use an agent only when student requests are vague or when the next tool call depends on prior tool results. See [docs/agent-vs-script.txt](docs/agent-vs-script.txt) for the full note.

## Files
- [docs/agent-tools.md](docs/agent-tools.md) — initial tool plan and scope boundary.
- [docs/agent-vs-script.txt](docs/agent-vs-script.txt) — agent vs script decision note.
- [tools/tool_schemas.json](tools/tool_schemas.json) — JSON schemas with `risk`, `policy`, `input_schema`, `output_schema`, and `example_call`.
- [agent-loop.js](agent-loop.js) — call-result loop, approval gate, and runaway limits.
- [tests/runaway-test.js](tests/runaway-test.js) — tests verifying all runaway stop reasons.
