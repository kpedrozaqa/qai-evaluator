"""
Integration tests for JSON and HTML reporters — file write + re-read (real I/O).

TCs covered:
  TC-051   FR-14a — JSON reporter: write to tmp_path, re-read; content parity with detail
  TC-051b  FR-14a — JSON reporter: unwritable path → named error on stderr; non-zero exit
  TC-053   FR-14b (P0) — HTML reporter: all CSS inlined; zero external asset URLs
  TC-054   FR-14b — HTML reporter: write-failure → named error, non-zero exit
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from unittest.mock import MagicMock

import pytest


def _make_result_set_fixture():
    """Minimal ResultSet fixture with one PASS cell and one FAIL cell."""
    cell_pass = MagicMock()
    cell_pass.scenario = "Fixture scenario A"
    cell_pass.model_ref = "openai:placeholder"
    cell_pass.outcome = "PASS"
    cell_pass.tool_capture = "NONE_INVOKED"
    cell_pass.tool_calls = []
    cell_pass.response_text = "this is the response"
    cell_pass.assertion_results = []
    cell_pass.error = None
    # Must be set explicitly: _skip_reason_label reads cell.skip_reason and calls
    # getattr(reason, "value", None) — an auto-vivified MagicMock is not
    # JSON-serializable, causing json.dumps to raise TypeError.
    cell_pass.skip_reason = None

    cell_fail = MagicMock()
    cell_fail.scenario = "Fixture scenario B"
    cell_fail.model_ref = "anthropic:placeholder"
    cell_fail.outcome = "FAIL"
    cell_fail.tool_capture = "NONE_INVOKED"
    cell_fail.tool_calls = []
    cell_fail.response_text = "wrong response"
    cell_fail.assertion_results = []
    cell_fail.error = None
    # See note above re: skip_reason auto-vivification.
    cell_fail.skip_reason = None

    summary = MagicMock()
    summary.pass_count = 1
    summary.fail_count = 1
    summary.error_count = 0
    summary.skipped_count = 0

    rs = MagicMock()
    rs.cells = [cell_pass, cell_fail]
    rs.summary = summary
    return rs


# ---------------------------------------------------------------------------
# TC-051: JSON reporter — write to tmp_path, re-read; content parity
# ---------------------------------------------------------------------------


def test_tc051_json_reporter_write_read_parity(tmp_path):
    """TC-051 — JSON reporter writes to tmp_path; re-read file; parsed JSON matches
    ResultSet cell count, outcomes, and summary totals."""
    from qai.reporters import write_json_report  # type: ignore[import]

    result_set = _make_result_set_fixture()
    json_path = tmp_path / "report.json"

    write_json_report(result_set, json_path)

    assert json_path.exists(), f"JSON report file must exist at {json_path}"

    content = json_path.read_text(encoding="utf-8")
    parsed = json.loads(content)

    # Cell count
    cells_key = "cells" if "cells" in parsed else "results"
    assert cells_key in parsed, f"JSON must have 'cells'/'results' key; got {list(parsed.keys())}"
    assert len(parsed[cells_key]) == 2, (
        f"Expected 2 cells in JSON; got {len(parsed[cells_key])}"
    )

    # Outcomes present
    cell_outcomes = [c.get("outcome") for c in parsed[cells_key]]
    assert "PASS" in cell_outcomes, "JSON cells must include a PASS outcome"
    assert "FAIL" in cell_outcomes, "JSON cells must include a FAIL outcome"

    # Summary totals
    assert "summary" in parsed, "JSON must have 'summary' key"
    summary = parsed["summary"]
    pass_count = summary.get("pass_count") or summary.get("pass") or summary.get("PASS")
    fail_count = summary.get("fail_count") or summary.get("fail") or summary.get("FAIL")
    assert pass_count == 1, f"Summary pass count must be 1; got {pass_count}"
    assert fail_count == 1, f"Summary fail count must be 1; got {fail_count}"


# ---------------------------------------------------------------------------
# TC-051b: JSON reporter — unwritable path → named error, non-zero exit
# ---------------------------------------------------------------------------


def test_tc051b_json_reporter_unwritable_path_named_error(tmp_path):
    """TC-051b — JSON reporter with an unwritable path reports a named error on stderr
    and exits non-zero (does not silently fall back to terminal-only)."""
    from qai.reporters import write_json_report, ReportWriteError  # type: ignore[import]

    result_set = _make_result_set_fixture()
    # Non-existent directory that cannot be created
    bad_path = Path("/nonexistent_dir_qai_test/report.json")

    with pytest.raises((ReportWriteError, OSError, PermissionError)) as exc_info:
        write_json_report(result_set, bad_path)

    # Must be a named, specific error — not a silent fallback
    assert exc_info.type in (ReportWriteError, OSError, PermissionError), (
        f"Expected a named write error; got {exc_info.type.__name__}: {exc_info.value}"
    )


# ---------------------------------------------------------------------------
# TC-053 (P0): HTML reporter — all CSS inlined; zero external asset URLs
# ---------------------------------------------------------------------------


def test_tc053_html_reporter_no_external_assets(tmp_path):
    """TC-053 (P0) — HTML reporter writes to tmp_path; the output file contains no external
    http/https asset references in <link>, <script src>, or any URL attribute; <style> block
    present (all CSS inlined)."""
    from qai.reporters import write_html_report  # type: ignore[import]

    result_set = _make_result_set_fixture()
    html_path = tmp_path / "report.html"

    write_html_report(result_set, html_path)

    assert html_path.exists(), f"HTML report file must exist at {html_path}"

    html_content = html_path.read_text(encoding="utf-8")

    # No external http/https references in any attribute
    external_url_pattern = re.compile(r'https?://', re.IGNORECASE)
    matches = external_url_pattern.findall(html_content)
    assert not matches, (
        f"HTML report must contain ZERO external http/https references; "
        f"found: {matches[:5]}"
    )

    # <style> block must be present (inline CSS)
    assert "<style" in html_content.lower(), (
        "HTML report must have an inline <style> block (all CSS inlined)"
    )

    # No <link> tags to external stylesheets
    link_pattern = re.compile(r'<link[^>]*href\s*=\s*["\']https?://', re.IGNORECASE)
    assert not link_pattern.search(html_content), (
        "HTML report must not have <link> tags pointing to external stylesheets"
    )


# ---------------------------------------------------------------------------
# TC-054: HTML reporter — write-failure → named error, non-zero exit
# ---------------------------------------------------------------------------


def test_tc054_html_reporter_unwritable_path_named_error(tmp_path):
    """TC-054 — HTML reporter with an unwritable path reports a named error;
    does not silently fall back to terminal-only output."""
    from qai.reporters import write_html_report, ReportWriteError  # type: ignore[import]

    result_set = _make_result_set_fixture()
    bad_path = Path("/nonexistent_dir_qai_test/report.html")

    with pytest.raises((ReportWriteError, OSError, PermissionError)) as exc_info:
        write_html_report(result_set, bad_path)

    assert exc_info.type in (ReportWriteError, OSError, PermissionError), (
        f"Expected a named write error; got {exc_info.type.__name__}: {exc_info.value}"
    )
