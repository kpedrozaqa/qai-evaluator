"""
Unit tests for the assertion evaluator — all three categories (FR-04c).

TCs covered:
  TC-017  FR-04c — text-contains: pass case
  TC-018  FR-04c — text-contains: fail case
  TC-019  FR-04c — regex: pass case
  TC-020  FR-04c — JSON-schema: pass case
  TC-021  FR-04c — JSON-schema: fail case
  TC-022  FR-04c — tool-call: pass (tool X was called)
  TC-023  FR-04c — tool-call: fail (wrong tool called)
  TC-024  FR-04c — negative tool-call (no tool called): pass
"""

from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import MagicMock

import pytest


def _make_cell(
    *,
    response_text: str = "",
    tool_calls: list | None = None,
    tool_capture_value: str = "NONE_INVOKED",
):
    """Build a minimal mock ResultCell for evaluator input."""
    cell = MagicMock()
    cell.response_text = response_text
    cell.tool_calls = tool_calls or []
    cell.tool_capture = tool_capture_value
    return cell


# ---------------------------------------------------------------------------
# TC-017: text-contains pass
# ---------------------------------------------------------------------------


def test_tc017_text_contains_pass():
    """TC-017 — text-contains evaluator on a response that contains the expected substring
    returns AssertionResult(outcome=PASS, category='text_contains')."""
    from qai.evaluator import evaluate_assertion, Assertion  # type: ignore[import]

    assertion = Assertion(category="text_contains", expected="hello")
    cell = _make_cell(response_text="The model said hello to the user.")

    result = evaluate_assertion(assertion=assertion, cell=cell)

    from qai.models import Outcome  # type: ignore[import]
    assert result.outcome == Outcome.PASS, f"Expected PASS, got {result.outcome!r}"
    assert result.category == "text_contains"


# ---------------------------------------------------------------------------
# TC-018: text-contains fail
# ---------------------------------------------------------------------------


def test_tc018_text_contains_fail():
    """TC-018 — text-contains evaluator on a response that does NOT contain the substring
    returns AssertionResult(outcome=FAIL, category='text_contains')."""
    from qai.evaluator import evaluate_assertion, Assertion  # type: ignore[import]

    assertion = Assertion(category="text_contains", expected="goodbye")
    cell = _make_cell(response_text="The model said hello to the user.")

    result = evaluate_assertion(assertion=assertion, cell=cell)

    from qai.models import Outcome  # type: ignore[import]
    assert result.outcome == Outcome.FAIL, f"Expected FAIL, got {result.outcome!r}"
    assert result.category == "text_contains"


# ---------------------------------------------------------------------------
# TC-019: regex pass
# ---------------------------------------------------------------------------


def test_tc019_regex_pass():
    """TC-019 — regex evaluator on a response matching the pattern returns PASS."""
    from qai.evaluator import evaluate_assertion, Assertion  # type: ignore[import]

    assertion = Assertion(category="regex", expected=r"\d+")
    cell = _make_cell(response_text="The answer is 42.")

    result = evaluate_assertion(assertion=assertion, cell=cell)

    from qai.models import Outcome  # type: ignore[import]
    assert result.outcome == Outcome.PASS, f"Expected PASS for regex match, got {result.outcome!r}"
    assert result.category == "regex"


# ---------------------------------------------------------------------------
# TC-020: JSON-schema pass
# ---------------------------------------------------------------------------


def test_tc020_json_schema_pass(schemas_dir):
    """TC-020 — JSON-schema evaluator on a valid response returns PASS."""
    from qai.evaluator import evaluate_assertion, Assertion  # type: ignore[import]

    schema_path = schemas_dir / "status_schema.json"
    assertion = Assertion(category="json_schema", expected=str(schema_path))
    cell = _make_cell(response_text='{"status": "ok"}')

    result = evaluate_assertion(assertion=assertion, cell=cell)

    from qai.models import Outcome  # type: ignore[import]
    assert result.outcome == Outcome.PASS, f"Expected PASS for valid JSON schema, got {result.outcome!r}"
    assert result.category == "json_schema"


# ---------------------------------------------------------------------------
# TC-021: JSON-schema fail
# ---------------------------------------------------------------------------


def test_tc021_json_schema_fail(schemas_dir):
    """TC-021 — JSON-schema evaluator on an invalid response (missing 'status' key) returns FAIL."""
    from qai.evaluator import evaluate_assertion, Assertion  # type: ignore[import]

    schema_path = schemas_dir / "status_schema.json"
    assertion = Assertion(category="json_schema", expected=str(schema_path))
    cell = _make_cell(response_text='{"result": "missing required key"}')

    result = evaluate_assertion(assertion=assertion, cell=cell)

    from qai.models import Outcome  # type: ignore[import]
    assert result.outcome == Outcome.FAIL, f"Expected FAIL for schema violation, got {result.outcome!r}"
    assert result.category == "json_schema"


# ---------------------------------------------------------------------------
# TC-022: tool-call pass (correct tool was called)
# ---------------------------------------------------------------------------


def test_tc022_tool_call_assertion_pass():
    """TC-022 — tool-call evaluator when the expected tool appears in tool_calls returns PASS."""
    from qai.evaluator import evaluate_assertion, Assertion  # type: ignore[import]
    from qai.models import ToolCall, ToolCapture  # type: ignore[import]

    tool_call = ToolCall(
        name="search",
        arguments={"query": "weather"},
        result="sunny",
        args_available=True,
        result_available=True,
    )
    assertion = Assertion(category="tool_call", expected="search")
    cell = _make_cell(
        tool_calls=[tool_call],
        tool_capture_value=ToolCapture.RECORDED,
    )

    result = evaluate_assertion(assertion=assertion, cell=cell)

    from qai.models import Outcome  # type: ignore[import]
    assert result.outcome == Outcome.PASS, f"Expected PASS when correct tool was called, got {result.outcome!r}"
    assert result.category == "tool_call"


# ---------------------------------------------------------------------------
# TC-023: tool-call fail (wrong tool called)
# ---------------------------------------------------------------------------


def test_tc023_tool_call_assertion_fail_wrong_tool():
    """TC-023 — tool-call evaluator when tool_calls contains the WRONG tool returns FAIL."""
    from qai.evaluator import evaluate_assertion, Assertion  # type: ignore[import]
    from qai.models import ToolCall, ToolCapture  # type: ignore[import]

    tool_call = ToolCall(
        name="calculate",  # wrong tool
        arguments={},
        result="42",
        args_available=True,
        result_available=True,
    )
    assertion = Assertion(category="tool_call", expected="search")
    cell = _make_cell(
        tool_calls=[tool_call],
        tool_capture_value=ToolCapture.RECORDED,
    )

    result = evaluate_assertion(assertion=assertion, cell=cell)

    from qai.models import Outcome  # type: ignore[import]
    assert result.outcome == Outcome.FAIL, f"Expected FAIL when wrong tool was called, got {result.outcome!r}"
    assert result.category == "tool_call"


# ---------------------------------------------------------------------------
# TC-024: negative tool-call (no tool should be called) — pass case
# ---------------------------------------------------------------------------


def test_tc024_no_tool_called_assertion_pass():
    """TC-024 — negative tool-call assertion ('no tool should be called') when tool_calls
    is empty and tool_capture = NONE_INVOKED returns PASS."""
    from qai.evaluator import evaluate_assertion, Assertion  # type: ignore[import]
    from qai.models import ToolCapture  # type: ignore[import]

    assertion = Assertion(category="tool_call_none", expected=None)
    cell = _make_cell(
        tool_calls=[],
        tool_capture_value=ToolCapture.NONE_INVOKED,
    )

    result = evaluate_assertion(assertion=assertion, cell=cell)

    from qai.models import Outcome  # type: ignore[import]
    assert result.outcome == Outcome.PASS, (
        f"Expected PASS for 'no tool called' assertion when no tools were invoked, "
        f"got {result.outcome!r}"
    )
