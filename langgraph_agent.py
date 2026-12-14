"""Campus Event Helper Agent built with LangGraph.

Uses a real langgraph.graph.StateGraph to orchestrate the call-result loop:
  [model] --(tool_calls)--> [tools (policy + approval gate)] --> [model]
     |                                                               |
     +--(final answer or budget stop)------------------------------> END

Runs completely offline using the shared tools/tool_schemas.json and mock data,
so anyone can test it without API keys after: pip install -r requirements.txt
"""

from __future__ import annotations

import json
import sys
import time
from typing import Any, Callable, TypedDict

from langgraph.graph import END, StateGraph

from agent_loop import (
    AVAILABLE_TOOLS,
    DEFAULT_LIMITS,
    DEFAULT_PROMPT,
    TOOL_POLICY,
    ask_for_approval,
    call_model,
    check_budget,
    execute_tool_call,
    get_tool_policy,
    print_banner,
)


class AgentState(TypedDict):
    messages: list[dict[str, Any]]
    pending_tool_calls: list[dict[str, Any]]
    turns: int
    tool_calls: int
    tool_calls_by_name: dict[str, int]
    failures: int
    started_at: float
    status: str
    reason: str
    answer: str


def build_agent_graph(
    *,
    limits: dict[str, int | float] | None = None,
    approval_handler: Callable[[str, dict[str, Any], str | None], bool] = ask_for_approval,
    model_fn: Callable[[list[dict[str, Any]], list[dict[str, Any]]], dict[str, Any]] = call_model,
    tool_executor: Callable[..., dict[str, Any]] = execute_tool_call,
    quiet: bool = False,
):
    """Build and compile a LangGraph StateGraph for the Campus Event Helper."""
    active_limits = {**DEFAULT_LIMITS, **(limits or {})}
    log = (lambda *args, **kwargs: None) if quiet else print

    def model_node(state: AgentState) -> dict[str, Any]:
        stop_reason = check_budget(state, active_limits, state["started_at"])
        if stop_reason:
            return {
                "status": "stopped",
                "reason": stop_reason,
                "pending_tool_calls": [],
            }

        turns = state["turns"] + 1
        response = model_fn(state["messages"], AVAILABLE_TOOLS)
        tool_calls = response.get("tool_calls") or []
        assistant_msg = response["message"]

        log(f"\n--- Step {turns} ---")
        log("MODEL:", assistant_msg["content"])
        for call in tool_calls:
            log(
                f"TOOL CALL: {call['name']} ({get_tool_policy(call['name'])})",
                call.get("arguments"),
            )

        updates: dict[str, Any] = {
            "turns": turns,
            "messages": [*state["messages"], assistant_msg],
            "pending_tool_calls": tool_calls,
        }
        if not tool_calls:
            updates["status"] = "completed"
            updates["answer"] = assistant_msg["content"]
        return updates

    def tools_node(state: AgentState) -> dict[str, Any]:
        messages = list(state["messages"])
        tool_calls_count = state["tool_calls"]
        by_name = dict(state["tool_calls_by_name"])
        failures = state["failures"]

        for call in state["pending_tool_calls"]:
            current_state = {
                "turns": state["turns"],
                "tool_calls": tool_calls_count,
                "failures": failures,
            }
            stop_reason = check_budget(
                current_state, active_limits, state["started_at"]
            )
            if stop_reason:
                return {
                    "messages": messages,
                    "tool_calls": tool_calls_count,
                    "tool_calls_by_name": by_name,
                    "failures": failures,
                    "pending_tool_calls": [],
                    "status": "stopped",
                    "reason": stop_reason,
                }

            count_for_tool = by_name.get(call["name"], 0)
            if count_for_tool >= active_limits["max_calls_per_tool"]:
                return {
                    "messages": messages,
                    "tool_calls": tool_calls_count,
                    "tool_calls_by_name": by_name,
                    "failures": failures,
                    "pending_tool_calls": [],
                    "status": "stopped",
                    "reason": "max_calls_per_tool",
                }

            tool_calls_count += 1
            by_name[call["name"]] = count_for_tool + 1

            try:
                result = tool_executor(call, approval_handler)
            except Exception as exc:  # noqa: BLE001
                result = {"ok": False, "error": str(exc), "tool": call["name"]}

            log("TOOL RESULT:", result)
            if not result.get("ok") and not result.get("rejected"):
                failures += 1

            messages.append(
                {
                    "role": "tool",
                    "tool_call_id": call.get("id", ""),
                    "name": call["name"],
                    "content": json.dumps(result),
                }
            )

        return {
            "messages": messages,
            "tool_calls": tool_calls_count,
            "tool_calls_by_name": by_name,
            "failures": failures,
            "pending_tool_calls": [],
        }

    def route_after_model(state: AgentState) -> str:
        if state.get("status") in {"completed", "stopped"}:
            return END
        if state.get("pending_tool_calls"):
            return "tools"
        return END

    def route_after_tools(state: AgentState) -> str:
        if state.get("status") == "stopped":
            return END
        return "model"

    graph = StateGraph(AgentState)
    graph.add_node("model", model_node)
    graph.add_node("tools", tools_node)
    graph.set_entry_point("model")
    graph.add_conditional_edges(
        "model", route_after_model, {"tools": "tools", END: END}
    )
    graph.add_conditional_edges(
        "tools", route_after_tools, {"model": "model", END: END}
    )

    return graph.compile()


def run_langgraph_agent(
    user_message: str,
    *,
    limits: dict[str, int | float] | None = None,
    approval_handler: Callable[[str, dict[str, Any], str | None], bool] = ask_for_approval,
    model_fn: Callable[[list[dict[str, Any]], list[dict[str, Any]]], dict[str, Any]] = call_model,
    tool_executor: Callable[..., dict[str, Any]] = execute_tool_call,
    quiet: bool = False,
) -> dict[str, Any]:
    active_limits = {**DEFAULT_LIMITS, **(limits or {})}
    app = build_agent_graph(
        limits=active_limits,
        approval_handler=approval_handler,
        model_fn=model_fn,
        tool_executor=tool_executor,
        quiet=quiet,
    )

    initial_state: AgentState = {
        "messages": [{"role": "user", "content": user_message}],
        "pending_tool_calls": [],
        "turns": 0,
        "tool_calls": 0,
        "tool_calls_by_name": {},
        "failures": 0,
        "started_at": time.monotonic(),
        "status": "running",
        "reason": "",
        "answer": "",
    }

    # Add LangGraph's own recursion_limit as a second safety net above max_turns.
    recursion_limit = max(25, int(active_limits["max_turns"]) * 3 + 5)
    final_state = app.invoke(
        initial_state, config={"recursion_limit": recursion_limit}
    )

    if final_state["status"] == "stopped":
        return {
            "status": "stopped",
            "reason": final_state["reason"],
            "state": final_state,
        }

    return {
        "status": "completed",
        "answer": final_state["answer"],
        "state": final_state,
    }


def main() -> int:
    print_banner()
    print("Runtime: LangGraph StateGraph\n")

    user_message = " ".join(sys.argv[1:]).strip()
    if not user_message:
        prompt = (
            "What events are you looking for?\n"
            f'(Press Enter for default: "{DEFAULT_PROMPT}")\n> '
        )
        user_message = input(prompt).strip() or DEFAULT_PROMPT

    print(f"\nUSER: {user_message}")
    outcome = run_langgraph_agent(user_message)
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
