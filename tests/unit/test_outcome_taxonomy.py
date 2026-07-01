"""
Unit tests for the outcome taxonomy and ToolCapture enum distinctions.

TCs covered:
  TC-014  FR-09/FR-13 — all four Outcome values (PASS/FAIL/ERROR/SKIPPED) are distinct
  TC-015  FR-14       — FAIL vs ERROR are different enum members
  TC-016  FR-11/FR-12 — ToolCapture RECORDED/NONE_INVOKED/NOT_APPLICABLE are three distinct values
  TC-025  FR-11/FR-12 — ToolCall args_available/result_available independently settable
"""

from __future__ import annotations

import pytest


# ---------------------------------------------------------------------------
# TC-014: all four Outcome values exist and are distinct
# ---------------------------------------------------------------------------


def test_tc014_outcome_enum_four_distinct_values():
    """TC-014 — Outcome enum has all four values (PASS/FAIL/ERROR/SKIPPED) and they are
    structurally distinct (no two share the same value or label)."""
    from qai.models import Outcome  # type: ignore[import]

    outcomes = [Outcome.PASS, Outcome.FAIL, Outcome.ERROR, Outcome.SKIPPED]
    values = [o.value if hasattr(o, "value") else o for o in outcomes]

    # All four must be distinct
    assert len(set(values)) == 4, (
        f"All four Outcome values must be distinct; got {values!r}"
    )

    # They must have string labels
    labels = []
    for o in outcomes:
        label = o.name if hasattr(o, "name") else str(o)
        labels.append(label)

    assert "PASS" in labels, "Outcome.PASS must have label 'PASS'"
    assert "FAIL" in labels, "Outcome.FAIL must have label 'FAIL'"
    assert "ERROR" in labels, "Outcome.ERROR must have label 'ERROR'"
    assert "SKIPPED" in labels, "Outcome.SKIPPED must have label 'SKIPPED'"

    assert len(set(labels)) == 4, (
        f"All four Outcome labels must be distinct; got {labels!r}"
    )


# ---------------------------------------------------------------------------
# TC-015: FAIL != ERROR (they are different members)
# ---------------------------------------------------------------------------


def test_tc015_fail_and_error_are_different():
    """TC-015 — Outcome.FAIL and Outcome.ERROR are different enum members
    (ran-but-assertion-unmet vs did-not-run)."""
    from qai.models import Outcome  # type: ignore[import]

    assert Outcome.FAIL != Outcome.ERROR, (
        "Outcome.FAIL (assertion evaluated, unmet) must NOT equal Outcome.ERROR (did not run)"
    )


# ---------------------------------------------------------------------------
# TC-016: ToolCapture three distinct values
# ---------------------------------------------------------------------------


def test_tc016_tool_capture_three_distinct_values():
    """TC-016 — ToolCapture enum has RECORDED/NONE_INVOKED/NOT_APPLICABLE and they are distinct."""
    from qai.models import ToolCapture  # type: ignore[import]

    captures = [
        ToolCapture.RECORDED,
        ToolCapture.NONE_INVOKED,
        ToolCapture.NOT_APPLICABLE,
    ]
    values = [c.value if hasattr(c, "value") else c for c in captures]

    assert len(set(values)) == 3, (
        f"All three ToolCapture values must be distinct; got {values!r}"
    )

    # NONE_INVOKED and NOT_APPLICABLE must be explicitly distinct (FR-11)
    assert ToolCapture.NONE_INVOKED != ToolCapture.NOT_APPLICABLE, (
        "NONE_INVOKED (zero tools called) must differ from NOT_APPLICABLE (call errored before tool phase)"
    )


# ---------------------------------------------------------------------------
# TC-025: ToolCall args_available / result_available flags independently settable
# ---------------------------------------------------------------------------


def test_tc025_tool_call_flags_independent():
    """TC-025 — ToolCall with args_available=True and result_available=False: both flags
    present; arguments accessible; result absent."""
    from qai.models import ToolCall  # type: ignore[import]

    tc = ToolCall(
        name="get_weather",
        arguments={"location": "Paris"},
        result=None,
        args_available=True,
        result_available=False,
    )

    assert tc.args_available is True
    assert tc.result_available is False
    assert tc.arguments is not None, "arguments must be accessible when args_available=True"
    assert tc.result is None, "result must be None when result_available=False"
    assert tc.name == "get_weather"
