"""Campus Event Helper Agent (Python offline demo).

Mirrors agent-loop.js using only the Python standard library:
- Loads tool schemas from tools/tool_schemas.json
- Enforces TOOL_POLICY (safe | approval_required | disabled)
- Enforces DEFAULT_LIMITS inside the call-result loop
- Prompts a human before write actions (save_event_shortlist)
"""

from __future__ import annotations

import concurrent.futures
import json
import re
import sys
import time
from pathlib import Path
from typing import Any, Callable

# Load tool schemas from the visible schema file so tool boundaries stay in one place.
SCHEMAS_PATH = Path(__file__).resolve().parent / "tools" / "tool_schemas.json"
ALL_SCHEMAS: list[dict[str, Any]] = json.loads(SCHEMAS_PATH.read_text(encoding="utf-8"))
AVAILABLE_TOOLS: list[dict[str, Any]] = [
    schema
    for schema in ALL_SCHEMAS
    if schema["name"] in {"search_campus_events", "save_event_shortlist"}
]

# Approval policy for every tool in this repo: safe | approval_required | disabled
TOOL_POLICY: dict[str, str] = {
    "search_campus_events": "safe",
    "get_event_details": "safe",
    "save_event_shortlist": "approval_required",
    "send_message": "disabled",
    "make_payment": "disabled",
    "update_database": "disabled",
}

# Default runaway-protection budgets enforced inside the call-result loop.
DEFAULT_LIMITS: dict[str, int | float] = {
    "max_turns": 8,
    "max_tool_calls": 12,
    "max_calls_per_tool": 4,
    "max_seconds": 30.0,
    "max_failures": 2,
    "max_concurrency": 1,
}

DEFAULT_PROMPT = (
    "Find AI campus events in Bengaluru on 2026-09-21 and save a shortlist."
)

# Safe read-only mock data for local testing without paid APIs.
MOCK_EVENTS: list[dict[str, str]] = [
    {
        "event_id": "evt_ai_clinic_001",
        "title": "AI Project Clinic",
        "city": "Bengaluru",
        "date": "2026-09-21",
        "topic": "AI",
        "venue": "Auditorium B",
        "source_url": "https://campus.example.edu/events/ai-clinic",
    },
    {
        "event_id": "evt_web_sprint_002",
        "title": "Web Dev Sprint",
        "city": "Bengaluru",
        "date": "2026-09-21",
        "topic": "open source",
        "venue": "Innovation Lab 2",
        "source_url": "https://campus.example.edu/events/web-sprint",
    },
    {
        "event_id": "evt_ml_jam_003",
        "title": "AI Prompting Jam",
        "city": "Pune",
        "date": "2026-09-22",
        "topic": "AI",
        "venue": "Seminar Hall 1",
        "source_url": "https://campus.example.edu/events/ml-jam",
    },
]

SAVED_SHORTLISTS: list[dict[str, Any]] = []


def search_campus_events(
    city: str = "", date: str = "", topic: str = "", max_results: int = 5
) -> dict[str, Any]:
    """Read-only search over mock public campus events."""
    if not city or not date or not topic:
        return {"events": [], "error": "city, date, and topic are required."}

    try:
        limit = min(max(int(max_results), 1), 10)
    except (TypeError, ValueError):
        limit = 5

    matches = [
        event
        for event in MOCK_EVENTS
        if event["city"].lower() == str(city).lower()
        and event["date"] == str(date)
        and event["topic"].lower() == str(topic).lower()
    ][:limit]

    return {
        "events": matches,
        "error": "No matching events found." if not matches else "",
    }


def save_event_shortlist(
    student_name: str = "",
    list_name: str = "",
    event_ids: list[str] | None = None,
) -> dict[str, Any]:
    """Write action that saves a named shortlist of event IDs."""
    if not student_name or not list_name or not event_ids:
        return {
            "shortlist_id": "",
            "saved_count": 0,
            "status": "failed",
            "error": "student_name, list_name, and non-empty event_ids are required.",
        }

    shortlist_id = f"sl_{len(SAVED_SHORTLISTS) + 1}"
    SAVED_SHORTLISTS.append(
        {
            "shortlist_id": shortlist_id,
            "student_name": student_name,
            "list_name": list_name,
            "event_ids": list(event_ids),
        }
    )

    return {
        "shortlist_id": shortlist_id,
        "saved_count": len(event_ids),
        "status": "saved",
        "error": "",
    }


TOOLS: dict[str, Callable[..., dict[str, Any]]] = {
    "search_campus_events": search_campus_events,
    "save_event_shortlist": save_event_shortlist,
}


def get_tool_policy(tool_name: str) -> str:
    return TOOL_POLICY.get(tool_name, "disabled")


def parse_search_args(user_text: str) -> dict[str, Any]:
    """Parse simple search fields from a natural-language prompt for the mock model."""
    lower = user_text.lower()

    city = "Bengaluru"
    for candidate in ("Bengaluru", "Pune", "Delhi", "Jaipur"):
        if candidate.lower() in lower:
            city = candidate
            break

    date_match = re.search(r"\b\d{4}-\d{2}-\d{2}\b", user_text)
    date = date_match.group(0) if date_match else "2026-09-21"

    topic = "AI"
    for candidate in ("open source", "web3", "design", "finance", "AI"):
        if candidate.lower() in lower:
            topic = candidate
            break

    return {"city": city, "date": date, "topic": topic, "max_results": 5}


def ask_for_approval(
    tool_name: str, args: dict[str, Any], reason: str | None = None
) -> bool:
    print("\n=== APPROVAL NEEDED ===")
    print("Tool:  ", tool_name)
    print("Args:  ", json.dumps(args, indent=2))
    if reason:
        print("Reason:", reason)

    choice = (
        input("Approve this action? (approve / reject) [or y / n]: ")
        .strip()
        .lower()
    )
    return choice in {"approve", "y", "yes"}


def execute_tool_call(
    tool_call: dict[str, Any],
    approval_handler: Callable[[str, dict[str, Any], str | None], bool] = ask_for_approval,
) -> dict[str, Any]:
    tool_name = tool_call["name"]
    args = tool_call.get("arguments") or {}
    policy = get_tool_policy(tool_name)

    if policy == "disabled":
        return {
            "ok": False,
            "error": f"Tool is disabled by policy: {tool_name}",
            "tool": tool_name,
        }

    tool = TOOLS.get(tool_name)
    if tool is None:
        return {
            "ok": False,
            "error": f"Unknown tool: {tool_name}",
            "tool": tool_name,
        }

    if policy == "approval_required":
        approved = approval_handler(tool_name, args, tool_call.get("reason"))
        if not approved:
            return {
                "ok": False,
                "rejected": True,
                "error": "Human rejected this tool call",
                "tool": tool_name,
            }

    result = tool(**args)
    return {"ok": True, "result": result}


def check_budget(
    state: dict[str, Any], limits: dict[str, int | float], started_at: float
) -> str | None:
    if state["turns"] >= limits["max_turns"]:
        return "max_turns"
    if state["tool_calls"] >= limits["max_tool_calls"]:
        return "max_tool_calls"
    if (time.monotonic() - started_at) > limits["max_seconds"]:
        return "timeout"
    if state["failures"] >= limits["max_failures"]:
        return "too_many_failures"
    return None


def call_model(
    messages: list[dict[str, Any]], tool_schemas: list[dict[str, Any]]
) -> dict[str, Any]:
    """Mock model call to demonstrate the full call-result loop offline.

    Replace this function with your real LLM SDK call (e.g. Gemini or OpenAI).
    """
    last_message = messages[-1]

    # Turn 1: search events (safe read-only tool).
    if last_message["role"] == "user":
        schema_names = {t["name"] for t in tool_schemas}
        if "search_campus_events" not in schema_names:
            return {
                "message": {
                    "role": "assistant",
                    "content": "I do not have a tool to search events.",
                },
                "tool_calls": [],
            }

        search_args = parse_search_args(last_message["content"])
        return {
            "message": {
                "role": "assistant",
                "content": (
                    f"Let me search for {search_args['topic']} events "
                    f"in {search_args['city']} on {search_args['date']}."
                ),
            },
            "tool_calls": [
                {
                    "id": "call_001",
                    "name": "search_campus_events",
                    "arguments": search_args,
                }
            ],
        }

    # Turn 2: after reading events, request write tool (approval_required).
    if (
        last_message["role"] == "tool"
        and last_message.get("name") == "search_campus_events"
    ):
        payload = json.loads(last_message["content"])
        result = payload["result"] if payload.get("ok") else payload

        if not payload.get("ok") or result.get("error"):
            return {
                "message": {
                    "role": "assistant",
                    "content": f"I could not find matching events: {result.get('error')}",
                },
                "tool_calls": [],
            }

        summary = "\n".join(
            f"- {e['title']} ({e['date']}, {e['venue']})" for e in result["events"]
        )
        return {
            "message": {
                "role": "assistant",
                "content": (
                    f"I found:\n{summary}\n"
                    "Asking for approval before saving your shortlist."
                ),
            },
            "tool_calls": [
                {
                    "id": "call_002",
                    "name": "save_event_shortlist",
                    "reason": "Saves the matching events to a named shortlist for later review.",
                    "arguments": {
                        "student_name": "Aarav",
                        "list_name": "Campus Event Shortlist",
                        "event_ids": [e["event_id"] for e in result["events"]],
                    },
                }
            ],
        }

    # Turn 3: handle either approval + saved result or human rejection.
    if (
        last_message["role"] == "tool"
        and last_message.get("name") == "save_event_shortlist"
    ):
        payload = json.loads(last_message["content"])
        if not payload.get("ok"):
            return {
                "message": {
                    "role": "assistant",
                    "content": (
                        f"Shortlist was not saved ({payload.get('error')}). "
                        "No changes were made."
                    ),
                },
                "tool_calls": [],
            }

        res = payload["result"]
        return {
            "message": {
                "role": "assistant",
                "content": (
                    f'Saved shortlist "{res["shortlist_id"]}" '
                    f'with {res["saved_count"]} event(s).'
                ),
            },
            "tool_calls": [],
        }

    return {"message": {"role": "assistant", "content": "Done."}, "tool_calls": []}


def _run_single_tool(
    call: dict[str, Any],
    tool_executor: Callable[..., dict[str, Any]],
    approval_handler: Callable[[str, dict[str, Any], str | None], bool],
) -> tuple[dict[str, Any], dict[str, Any]]:
    try:
        return call, tool_executor(call, approval_handler)
    except Exception as exc:  # noqa: BLE001
        return call, {"ok": False, "error": str(exc), "tool": call["name"]}


def run_agent(
    user_message: str,
    *,
    limits: dict[str, int | float] | None = None,
    approval_handler: Callable[[str, dict[str, Any], str | None], bool] = ask_for_approval,
    model_fn: Callable[[list[dict[str, Any]], list[dict[str, Any]]], dict[str, Any]] = call_model,
    tool_executor: Callable[..., dict[str, Any]] = execute_tool_call,
    quiet: bool = False,
) -> dict[str, Any]:
    active_limits = {**DEFAULT_LIMITS, **(limits or {})}
    log = (lambda *args, **kwargs: None) if quiet else print

    started_at = time.monotonic()
    state: dict[str, Any] = {
        "turns": 0,
        "tool_calls": 0,
        "tool_calls_by_name": {},
        "failures": 0,
        "messages": [{"role": "user", "content": user_message}],
    }

    while True:
        pre_model_stop = check_budget(state, active_limits, started_at)
        if pre_model_stop:
            return {"status": "stopped", "reason": pre_model_stop, "state": state}

        state["turns"] += 1
        response = model_fn(state["messages"], AVAILABLE_TOOLS)
        tool_calls = response.get("tool_calls") or []

        log(f"\n--- Step {state['turns']} ---")
        log("MODEL:", response["message"]["content"])
        for call in tool_calls:
            log(
                f"TOOL CALL: {call['name']} ({get_tool_policy(call['name'])})",
                call.get("arguments"),
            )

        state["messages"].append(response["message"])

        if not tool_calls:
            return {
                "status": "completed",
                "answer": response["message"]["content"],
                "state": state,
            }

        batch_size = max(1, int(active_limits["max_concurrency"]))
        for i in range(0, len(tool_calls), batch_size):
            batch = tool_calls[i : i + batch_size]

            for call in batch:
                pre_tool_stop = check_budget(state, active_limits, started_at)
                if pre_tool_stop:
                    return {
                        "status": "stopped",
                        "reason": pre_tool_stop,
                        "state": state,
                    }

                count_for_tool = state["tool_calls_by_name"].get(call["name"], 0)
                if count_for_tool >= active_limits["max_calls_per_tool"]:
                    return {
                        "status": "stopped",
                        "reason": "max_calls_per_tool",
                        "state": state,
                    }

                state["tool_calls"] += 1
                state["tool_calls_by_name"][call["name"]] = count_for_tool + 1

            if batch_size == 1 or len(batch) == 1:
                settled = [
                    _run_single_tool(call, tool_executor, approval_handler)
                    for call in batch
                ]
            else:
                with concurrent.futures.ThreadPoolExecutor(
                    max_workers=batch_size
                ) as pool:
                    settled = list(
                        pool.map(
                            lambda c: _run_single_tool(
                                c, tool_executor, approval_handler
                            ),
                            batch,
                        )
                    )

            for call, result in settled:
                log("TOOL RESULT:", result)
                if not result.get("ok") and not result.get("rejected"):
                    state["failures"] += 1

                state["messages"].append(
                    {
                        "role": "tool",
                        "tool_call_id": call.get("id", ""),
                        "name": call["name"],
                        "content": json.dumps(result),
                    }
                )


def print_banner() -> None:
    print("=================================================")
    print("  Campus Event Helper Agent (Python Offline Demo)")
    print("=================================================")
    print("Sample events you can search:")
    for event in MOCK_EVENTS:
        print(
            f"  - {event['topic']} | {event['city']} | {event['date']} ({event['title']})"
        )
    print()


def main() -> int:
    print_banner()

    user_message = " ".join(sys.argv[1:]).strip()
    if not user_message:
        prompt = (
            "What events are you looking for?\n"
            f'(Press Enter for default: "{DEFAULT_PROMPT}")\n> '
        )
        user_message = input(prompt).strip() or DEFAULT_PROMPT

    print(f"\nUSER: {user_message}")

    outcome = run_agent(user_message)
    if outcome["status"] == "stopped":
        print(
            f"\nSTOPPED ({outcome['reason']}) after "
            f"{outcome['state']['turns']} turn(s)."
        )
        return 0

    print("\nFINAL ANSWER:\n" + outcome["answer"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
