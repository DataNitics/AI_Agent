"""Tests for the LangGraph StateGraph agent implementation."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from agent_loop import DEFAULT_LIMITS
from langgraph_agent import run_langgraph_agent

RUNAWAY_PROMPT = (
    "Keep searching until you find a guaranteed free hackathon with unlimited retries."
)


class TestLangGraphAgent(unittest.TestCase):
    def test_approve_flow(self) -> None:
        result = run_langgraph_agent(
            "Find AI events in Pune on 2026-09-22",
            quiet=True,
            approval_handler=lambda _name, _args, _reason: True,
        )
        self.assertEqual(result["status"], "completed")
        self.assertIn("Saved shortlist", result["answer"])

    def test_reject_flow(self) -> None:
        result = run_langgraph_agent(
            "Find AI events in Pune on 2026-09-22",
            quiet=True,
            approval_handler=lambda _name, _args, _reason: False,
        )
        self.assertEqual(result["status"], "completed")
        self.assertIn("No changes were made", result["answer"])

    def test_max_turns_guard(self) -> None:
        result = run_langgraph_agent(
            RUNAWAY_PROMPT,
            quiet=True,
            limits={
                **DEFAULT_LIMITS,
                "max_turns": 2,
                "max_tool_calls": 20,
                "max_calls_per_tool": 20,
            },
            model_fn=lambda _msgs, _tools: {
                "message": {"role": "assistant", "content": "Looping..."},
                "tool_calls": [
                    {
                        "id": "loop_call",
                        "name": "search_campus_events",
                        "arguments": {
                            "city": "Bengaluru",
                            "date": "2026-09-21",
                            "topic": "AI",
                            "max_results": 5,
                        },
                    }
                ],
            },
        )
        self.assertEqual(result["status"], "stopped")
        self.assertEqual(result["reason"], "max_turns")

    def test_too_many_failures_guard(self) -> None:
        def failing_executor(_call, _approval):
            raise RuntimeError("Upstream API 503")

        result = run_langgraph_agent(
            RUNAWAY_PROMPT,
            quiet=True,
            limits={
                **DEFAULT_LIMITS,
                "max_turns": 10,
                "max_tool_calls": 10,
                "max_failures": 2,
            },
            tool_executor=failing_executor,
            model_fn=lambda _msgs, _tools: {
                "message": {"role": "assistant", "content": "Retrying..."},
                "tool_calls": [
                    {
                        "id": "fail_call",
                        "name": "search_campus_events",
                        "arguments": {
                            "city": "Bengaluru",
                            "date": "2026-09-21",
                            "topic": "AI",
                            "max_results": 5,
                        },
                    }
                ],
            },
        )
        self.assertEqual(result["status"], "stopped")
        self.assertEqual(result["reason"], "too_many_failures")


if __name__ == "__main__":
    unittest.main()
