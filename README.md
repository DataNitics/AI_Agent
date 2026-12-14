# Campus Event Helper

A minimal hackathon tool-calling agent that searches public campus events and saves a shortlist with a human approval gate.

## Run locally

```powershell
node agent-loop.js
```

Run the runaway-guard tests:

```powershell
node tests/runaway-test.js
```

When the agent requests `save_event_shortlist`, the terminal prints the tool name, arguments, and reason, then waits for you to type `approve` or `reject`.

## Default limits

Runaway protection budgets are defined in `DEFAULT_LIMITS` inside [agent-loop.js](agent-loop.js) and checked before every model call and tool call:

| Limit | Default | Stop reason |
| --- | --- | --- |
| `maxTurns` | `8` | `max_turns` |
| `maxToolCalls` | `12` | `max_tool_calls` |
| `maxCallsPerTool` | `4` | `max_calls_per_tool` |
| `maxMs` | `30000` (30s) | `timeout` |
| `maxFailures` | `2` | `too_many_failures` |
| `maxConcurrency` | `1` | Bounds parallel tool execution per turn |

## Tool safety policy

Every tool is classified in [tools/tool_schemas.json](tools/tool_schemas.json) and enforced in `TOOL_POLICY` inside [agent-loop.js](agent-loop.js):

| Tool | Policy | Why |
| --- | --- | --- |
| `search_campus_events` | `safe` | Read-only search over public event data. Cannot change state. |
| `get_event_details` | `safe` | Read-only lookup for rules, fee, and deadline. Cannot change state. |
| `save_event_shortlist` | `approval_required` | Write action that saves a shortlist for a student. A human must review the tool name and arguments before it runs. |
| `send_message` | `disabled` | External communication cannot be undone; blocked in this version. |
| `make_payment` | `disabled` | Financial action is too risky for an unverified agent; blocked in this version. |
| `update_database` | `disabled` | Broad database mutation is out of scope; blocked in this version. |

## Files

- [docs/agent-tools.md](docs/agent-tools.md) — initial tool plan and scope boundary.
- [docs/agent-vs-script.txt](docs/agent-vs-script.txt) — why the main flow uses an agent and which parts stay as scripts.
- [tools/tool_schemas.json](tools/tool_schemas.json) — JSON schemas with `risk`, `policy`, `input_schema`, `output_schema`, and `example_call`.
- [agent-loop.js](agent-loop.js) — call-result loop with pre-execution approval gate, runaway limits, and per-turn logging.
- [tests/runaway-test.js](tests/runaway-test.js) — tests verifying the agent stops safely on runaway loops.
