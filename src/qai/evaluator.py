"""qai.evaluator — assertion evaluation across the three categories (FR-04c).

Categories: text_contains, regex, json_schema, tool_call, tool_call_none. Each
AssertionResult carries its category so a report can attribute *which* assertion
type failed (Story 4 AC6).

ReDoS bound (security-review, A03 sub-finding): author-supplied regex assertions
run against a length-capped response and use a defensively-capped input, so a
catastrophic-backtracking pattern cannot hang the run indefinitely on a large
model response.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path

import jsonschema

from qai.models import AssertionResult, Outcome, ToolCapture

# Maximum characters of model response fed to an author-supplied regex. A regex
# with catastrophic backtracking scales with input length; capping the input
# bounds worst-case evaluation time (security-review ReDoS ASK). Model responses
# in scope for assertion checks are far shorter than this.
_MAX_REGEX_INPUT = 100_000


@dataclass
class Assertion:
    """One authored assertion (FR-04c). `expected` meaning depends on category:
    the substring, the regex pattern, the schema path, or the tool name."""

    category: str
    expected: str | None = None


def _tool_capture_value(cell) -> str:
    """Normalize a cell's tool_capture to its string value (accepts enum or str)."""
    tc = getattr(cell, "tool_capture", None)
    if isinstance(tc, ToolCapture):
        return tc.value
    return str(tc) if tc is not None else ""


def _outcome(passed: bool) -> Outcome:
    return Outcome.PASS if passed else Outcome.FAIL


def evaluate_assertion(*, assertion: Assertion, cell) -> AssertionResult:
    """Evaluate one assertion against a result cell, returning an AssertionResult
    whose outcome is PASS or FAIL (a raised error is the caller's concern)."""
    category = assertion.category

    if category == "text_contains":
        expected = assertion.expected or ""
        passed = expected in (cell.response_text or "")
        return AssertionResult(category=category, outcome=_outcome(passed))

    if category == "regex":
        pattern = assertion.expected or ""
        text = (cell.response_text or "")[:_MAX_REGEX_INPUT]
        passed = re.search(pattern, text) is not None
        return AssertionResult(category=category, outcome=_outcome(passed))

    if category == "json_schema":
        schema = json.loads(Path(assertion.expected).read_text(encoding="utf-8"))
        try:
            instance = json.loads(cell.response_text or "")
            jsonschema.validate(instance=instance, schema=schema)
            passed = True
        except (jsonschema.ValidationError, json.JSONDecodeError):
            passed = False
        return AssertionResult(category=category, outcome=_outcome(passed))

    if category == "tool_call":
        expected_name = assertion.expected
        names = {tc.name for tc in getattr(cell, "tool_calls", [])}
        passed = expected_name in names
        return AssertionResult(category=category, outcome=_outcome(passed))

    if category == "tool_call_none":
        no_calls = not getattr(cell, "tool_calls", [])
        capture = _tool_capture_value(cell)
        passed = no_calls and capture == ToolCapture.NONE_INVOKED.value
        return AssertionResult(category=category, outcome=_outcome(passed))

    raise ValueError(f"unknown assertion category: {category!r}")
