"""Tests for the Python agent loop, approval gate, and runaway guards."""

from __future__ import annotations

import sys
import time
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from agent_loop import DEFAULT_LIMITS, execute_tool_call, run_agent

RUNAWAY_PROMPT = (
    "Keep searching until you find a guaranteed free hackathon with unlimited retries."
)


class TestAgentLoopPython(unittest.TestCase):
    def test_max_calls_per_tool(self) -> None:
        result = run_agent(
            RUNAWAY_PROMPT,
            quiet=True,
            limits={
                **DEFAULT_LIMITS,
                "max_turns": 10,
                "max_tool_calls": 20,
                "max_calls_per_tool": 3,
            },
            model_fn=lambda _msgs, _tools: {
                "message": {"role": "assistant", "content": "Searching again..."},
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
        self.assertEqual(result["reason"], "max_calls_per_tool")

    def test_max_turns(self) -> None:
        result = run_agent(
            RUNAWAY_PROMPT,
            quiet=True,
            limits={
                **DEFAULT_LIMITS,
                "max_turns": 3,
                "max_tool_calls": 20,
                "max_calls_per_tool": 20,
            },
            model_fn=lambda _msgs, _tools: {
                "message": {"role": "assistant", "content": "Trying again..."},
                "tool_calls": [
                    {
                        "id": "turn_call",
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

    def test_max_tool_calls(self) -> None:
        result = run_agent(
            RUNAWAY_PROMPT,
            quiet=True,
            limits={
                **DEFAULT_LIMITS,
                "max_turns": 10,
                "max_tool_calls": 2,
                "max_calls_per_tool": 10,
            },
            model_fn=lambda _msgs, _tools: {
                "message": {"role": "assistant", "content": "Calling tool..."},
                "tool_calls": [
                    {
                        "id": "tc_1",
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
        self.assertEqual(result["reason"], "max_tool_calls")

    def test_too_many_failures(self) -> None:
        def failing_executor(_call, _approval):
            raise RuntimeError("Upstream API 503")

        result = run_agent(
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

    def test_timeout(self) -> None:
        def slow_model(_msgs, _tools):
            time.sleep(0.05)
            return {
                "message": {"role": "assistant", "content": "Slow response..."},
                "tool_calls": [
                    {
                        "id": "slow_call",
                        "name": "search_campus_events",
                        "arguments": {
                            "city": "Bengaluru",
                            "date": "2026-09-21",
                            "topic": "AI",
                            "max_results": 5,
                        },
                    }
                ],
            }

        result = run_agent(
            RUNAWAY_PROMPT,
            quiet=True,
            limits={
                **DEFAULT_LIMITS,
                "max_seconds": 0.03,
                "max_turns": 10,
                "max_tool_calls": 10,
            },
            model_fn=slow_model,
        )
        self.assertEqual(result["status"], "stopped")
        self.assertEqual(result["reason"], "timeout")

    def test_approve_and_reject_flow(self) -> None:
        approved = run_agent(
            "Find AI events in Pune on 2026-09-22",
            quiet=True,
            approval_handler=lambda _name, _args, _reason: True,
        )
        self.assertEqual(approved["status"], "completed")
        self.assertIn("Saved shortlist", approved["answer"])

        rejected = run_agent(
            "Find AI events in Pune on 2026-09-22",
            quiet=True,
            approval_handler=lambda _name, _args, _reason: False,
        )
        self.assertEqual(rejected["status"], "completed")
        self.assertIn("No changes were made", rejected["answer"])

    def test_disabled_tool_is_blocked(self) -> None:
        res = execute_tool_call({"name": "make_payment", "arguments": {"amount": 100}})
        self.assertFalse(res["ok"])
        self.assertIn("disabled", res["error"])


if __name__ == "__main__":
    unittest.main()
