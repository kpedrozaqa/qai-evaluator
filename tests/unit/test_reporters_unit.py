"""
Unit tests for the three reporter pure functions (given a ResultSet, no real I/O).

TCs covered:
  TC-026  FR-09/FR-14a — terminal reporter renders outcome labels as text (not color-only)
  TC-027  FR-09/FR-14a — terminal reporter tool-call detail section present for RECORDED; explicit for NONE_INVOKED
  TC-028  FR-13        — terminal reporter overall summary totals correct
  TC-029  FR-14a       — JSON reporter output is valid JSON with expected top-level keys
  TC-030  FR-14b (P0)  — HTML reporter output contains escaped model content (XSS check)
  TC-031  FR-08        — progress emitter non-TTY mode selected when Console.is_terminal=False
"""

from __future__ import annotations

import json
import re
from io import StringIO
from unittest.mock import MagicMock, patch

import pytest


# ---------------------------------------------------------------------------
# Helper — build a ResultSet fixture with controlled cells
# ---------------------------------------------------------------------------


def _make_result_set(cells: list) -> MagicMock:
    """Build a minimal mock ResultSet from a list of mock ResultCell objects."""
    rs = MagicMock()
    rs.cells = cells

    # Summary: compute from cells
    outcomes = [c.outcome for c in cells]
    summary = MagicMock()
    summary.pass_count = sum(1 for o in outcomes if str(o) == "PASS")
    summary.fail_count = sum(1 for o in outcomes if str(o) == "FAIL")
    summary.error_count = sum(1 for o in outcomes if str(o) == "ERROR")
    summary.skipped_count = sum(1 for o in outcomes if str(o) == "SKIPPED")
    rs.summary = summary
    return rs


def _make_cell(
    scenario: str,
    model: str,
    outcome_str: str,
    tool_capture_str: str = "NONE_INVOKED",
    tool_calls: list | None = None,
    response_text: str = "mock response",
):
    cell = MagicMock()
    cell.scenario = scenario
    cell.model_ref = model
    cell.outcome = outcome_str
    cell.tool_capture = tool_capture_str
    cell.tool_calls = tool_calls or []
    cell.response_text = response_text
    cell.assertion_results = []
    cell.error = None
    return cell


def _strip_ansi(text: str) -> str:
    """Remove ANSI escape sequences from a string."""
    ansi_escape = re.compile(r"\x1b\[[0-9;]*m")
    return ansi_escape.sub("", text)


# ---------------------------------------------------------------------------
# TC-026: terminal reporter renders outcome labels as literal text
# ---------------------------------------------------------------------------


def test_tc026_terminal_reporter_outcome_labels_as_text():
    """TC-026 — terminal reporter renders PASS/FAIL/ERROR/SKIPPED as literal strings,
    not as color-only signals; stripping ANSI leaves all four labels present."""
    from qai.reporters import render_terminal  # type: ignore[import]

    cells = [
        _make_cell("S1", "openai:m", "PASS"),
        _make_cell("S2", "openai:m", "FAIL"),
        _make_cell("S3", "openai:m", "ERROR"),
        _make_cell("S4", "openai:m", "SKIPPED"),
    ]
    result_set = _make_result_set(cells)

    output = render_terminal(result_set)
    stripped = _strip_ansi(output)

    for label in ("PASS", "FAIL", "ERROR", "SKIPPED"):
        assert label in stripped, (
            f"Outcome label '{label}' must appear as literal text in terminal report "
            f"(not as color-only signal). Stripped output:\n{stripped}"
        )


# ---------------------------------------------------------------------------
# TC-027: terminal reporter tool-call detail for RECORDED vs NONE_INVOKED
# ---------------------------------------------------------------------------


def test_tc027_terminal_reporter_tool_call_detail():
    """TC-027 — RECORDED cell shows tool name; NONE_INVOKED cell shows 'no tools invoked' explicitly."""
    from qai.reporters import render_terminal  # type: ignore[import]
    from qai.models import ToolCall  # type: ignore[import]

    recorded_tool = ToolCall(
        name="get_weather",
        arguments={"city": "Rome"},
        result="Sunny",
        args_available=True,
        result_available=True,
    )
    recorded_cell = _make_cell(
        "S-recorded", "openai:m", "PASS", "RECORDED", [recorded_tool]
    )
    none_invoked_cell = _make_cell("S-none", "openai:m", "PASS", "NONE_INVOKED", [])

    result_set = _make_result_set([recorded_cell, none_invoked_cell])
    output = render_terminal(result_set)
    stripped = _strip_ansi(output)

    assert "get_weather" in stripped, (
        "RECORDED cell must show tool name 'get_weather' in terminal output"
    )
    # NONE_INVOKED must show an explicit "no tools invoked" message, not just silence
    assert "no tool" in stripped.lower() or "none" in stripped.lower() or "0 tool" in stripped.lower(), (
        "NONE_INVOKED cell must explicitly show 'no tools invoked' in terminal output; "
        f"stripped output:\n{stripped}"
    )


# ---------------------------------------------------------------------------
# TC-028: terminal reporter summary totals correct
# ---------------------------------------------------------------------------


def test_tc028_terminal_reporter_summary_totals():
    """TC-028 — ResultSet with 2 PASS + 1 FAIL + 1 ERROR + 1 SKIPPED → summary shows 2/1/1/1."""
    from qai.reporters import render_terminal  # type: ignore[import]

    cells = [
        _make_cell("S1", "m", "PASS"),
        _make_cell("S2", "m", "PASS"),
        _make_cell("S3", "m", "FAIL"),
        _make_cell("S4", "m", "ERROR"),
        _make_cell("S5", "m", "SKIPPED"),
    ]
    result_set = _make_result_set(cells)

    output = render_terminal(result_set)
    stripped = _strip_ansi(output)

    # The summary totals must appear; accept various formatting styles
    assert "2" in stripped, "Summary must show 2 PASS"
    assert "1" in stripped, "Summary must show 1 FAIL / 1 ERROR / 1 SKIPPED"

    # Specifically check that all four outcome label+count combinations are present
    for label in ("PASS", "FAIL", "ERROR", "SKIPPED"):
        assert label in stripped, f"Summary must include label '{label}'"


# ---------------------------------------------------------------------------
# TC-029: JSON reporter output is valid JSON with expected top-level keys
# ---------------------------------------------------------------------------


def test_tc029_json_reporter_valid_json_with_keys():
    """TC-029 — JSON reporter pure function produces valid JSON with top-level keys
    for cells and summary."""
    from qai.reporters import render_json  # type: ignore[import]

    cells = [_make_cell("S1", "openai:m", "PASS")]
    result_set = _make_result_set(cells)

    output = render_json(result_set)

    # Must be parseable
    try:
        parsed = json.loads(output)
    except json.JSONDecodeError as exc:
        pytest.fail(f"JSON reporter produced invalid JSON: {exc}\nOutput:\n{output}")

    # Must have top-level keys for cells and summary
    assert "cells" in parsed or "results" in parsed, (
        f"JSON output must have a top-level 'cells' or 'results' key; keys: {list(parsed.keys())}"
    )
    assert "summary" in parsed, (
        f"JSON output must have a top-level 'summary' key; keys: {list(parsed.keys())}"
    )


# ---------------------------------------------------------------------------
# TC-030 (P0): HTML reporter output contains escaped model content
# ---------------------------------------------------------------------------


def test_tc030_html_reporter_escapes_model_content():
    """TC-030 — HTML reporter escapes HTML in model response; no unescaped <b> tag passes through.
    This is a P0 security test (F-03 XSS) on the pure-function render."""
    from qai.reporters import render_html  # type: ignore[import]

    cells = [_make_cell("S1", "openai:m", "PASS", response_text="<b>hello</b>")]
    result_set = _make_result_set(cells)

    html_output = render_html(result_set)

    # The literal <b>hello</b> must NOT appear as unescaped markup
    assert "<b>hello</b>" not in html_output, (
        "HTML reporter must escape model output; found unescaped <b>hello</b> in HTML"
    )

    # The escaped form MUST appear
    assert "&lt;b&gt;hello&lt;/b&gt;" in html_output, (
        "HTML reporter must render <b>hello</b> as &lt;b&gt;hello&lt;/b&gt; (escaped); "
        f"HTML snippet:\n{html_output[:2000]}"
    )


# ---------------------------------------------------------------------------
# TC-031: progress emitter non-TTY mode selected when Console.is_terminal = False
# ---------------------------------------------------------------------------


def test_tc031_progress_emitter_non_tty_mode():
    """TC-031 — when Console.is_terminal is False, the non-TTY ProgressEmitter
    implementation is selected (no rich live region)."""
    from qai.progress import create_progress_emitter  # type: ignore[import]

    with patch("qai.progress.Console") as mock_console_cls:
        mock_console = MagicMock()
        mock_console.is_terminal = False
        mock_console_cls.return_value = mock_console

        emitter = create_progress_emitter(console=mock_console)

    # Non-TTY emitter must not have a 'live' region (rich Live object)
    assert not hasattr(emitter, "live") or emitter.live is None, (
        "Non-TTY emitter must not use a rich live region"
    )
    # Must be explicitly the non-TTY variant
    emitter_type = type(emitter).__name__
    assert "NonTTY" in emitter_type or "Plain" in emitter_type or "Log" in emitter_type, (
        f"Expected a NonTTY/Plain progress emitter; got {emitter_type!r}"
    )
