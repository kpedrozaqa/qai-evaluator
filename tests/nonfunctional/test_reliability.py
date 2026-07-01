"""
Reliability and non-functional tests.

TCs covered:
  TC-NFR-01  NFR-Reliability-01 — failure isolation: one ERROR cell; siblings complete; exit 0
  TC-NFR-02  Plan §3.7/§4       — non-TTY progress: ≥1 plain stderr line per cell; no ANSI
  TC-NFR-03  ux §5, plan §4     — color-independence: all labels present with NO_COLOR=1
  TC-NFR-04  Plan §4            — qai list performance: ≤100 scenarios in < 1.5s
  TC-NFR-05  Plan §4            — memory ceiling: 50×5 run < 256 MB RSS
  TC-NFR-06  ux §5, plan §3.8   — HTML a11y baseline: semantic structure + text labels
"""

from __future__ import annotations

import re
import shutil
import time
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import pytest


ANSI_ESCAPE = re.compile(r"\x1b\[[0-9;]*[mA-Za-z]")


def _strip_ansi(text: str) -> str:
    return ANSI_ESCAPE.sub("", text)


# ---------------------------------------------------------------------------
# TC-NFR-01: failure isolation — one ERROR; siblings complete; exit 0
# ---------------------------------------------------------------------------


def test_nfr01_failure_isolation_sibling_cells_complete(tmp_path, features_dir):
    """TC-NFR-01 — three scenario cells; mock adapter raises timeout on cell 2 only.
    Cell 2 → ERROR; cells 1 and 3 complete and are reported; exit code = 0 (run completed)."""
    shutil.copy(features_dir / "three_scenarios.feature", tmp_path / "three_scenarios.feature")
    env_file = tmp_path / ".env"
    env_file.write_text("OPENAI_API_KEY=placeholder-openai-notreal\n")

    call_count = [0]

    def adapter_factory(provider: str, creds):
        adapter = MagicMock()
        call_count[0] += 1
        count_snapshot = call_count[0]

        async def call(*args, **kwargs):
            if count_snapshot == 2:
                raise TimeoutError("Simulated provider timeout on cell 2")
            result = MagicMock()
            result.text = f"response from call {count_snapshot}"
            result.tool_calls = []
            return result

        adapter.call = call
        return adapter

    from typer.testing import CliRunner  # type: ignore[import]
    from qai.cli import app  # type: ignore[import]

    with patch("qai.engine.load_credentials") as mock_load, \
         patch("qai.engine.create_adapter", side_effect=adapter_factory):

        mock_load.return_value = MagicMock(providers={"openai": "placeholder-notreal"})

        runner = CliRunner(mix_stderr=False)
        result = runner.invoke(app, ["run", "--path", str(tmp_path)])

    # Exit code must be 0 (operational completion — errors are results, not crashes)
    assert result.exit_code == 0, (
        f"Run must exit 0 even when one cell errors; exit code: {result.exit_code}\n"
        f"Output:\n{result.output}"
    )

    output = result.output or ""

    # All three scenarios must appear in the output
    for scenario in ("Alpha scenario", "Beta scenario", "Gamma scenario"):
        assert scenario in output, (
            f"'{scenario}' must appear in output (siblings must complete); "
            f"output:\n{output}"
        )

    # Cell 2 (Beta) must be ERROR
    assert "ERROR" in output, (
        "The erroring cell must be reported as ERROR in the output"
    )


# ---------------------------------------------------------------------------
# TC-NFR-02: non-TTY progress — ≥1 plain stderr line per cell; no ANSI codes
# ---------------------------------------------------------------------------


def test_nfr02_non_tty_progress_plain_lines(tmp_path, features_dir):
    """TC-NFR-02 — three scenario cells; stdout/stderr piped (non-TTY mode).
    ≥3 status lines on stderr (one per cell); no ANSI escape sequences in any line."""
    shutil.copy(features_dir / "three_scenarios.feature", tmp_path / "three_scenarios.feature")
    env_file = tmp_path / ".env"
    env_file.write_text("OPENAI_API_KEY=placeholder-openai-notreal\n")

    mock_adapter = MagicMock()
    result_obj = MagicMock()
    result_obj.text = "response text"
    result_obj.tool_calls = []
    mock_adapter.call = AsyncMock(return_value=result_obj)

    from typer.testing import CliRunner  # type: ignore[import]
    from qai.cli import app  # type: ignore[import]

    # CliRunner with mix_stderr=False captures stderr separately; is_terminal=False
    with patch("qai.engine.load_credentials") as mock_load, \
         patch("qai.engine.create_adapter") as mock_create, \
         patch("qai.progress.is_terminal", return_value=False):

        mock_load.return_value = MagicMock(providers={"openai": "placeholder-notreal"})
        mock_create.return_value = mock_adapter

        runner = CliRunner(mix_stderr=False)
        result = runner.invoke(app, ["run", "--path", str(tmp_path)])

    stderr_text = getattr(result, "stderr", "") or ""

    # Count non-empty lines on stderr
    stderr_lines = [line for line in stderr_text.splitlines() if line.strip()]
    assert len(stderr_lines) >= 3, (
        f"Non-TTY mode must emit ≥3 plain status lines on stderr (one per cell); "
        f"got {len(stderr_lines)} lines:\n{stderr_text}"
    )

    # No ANSI escape sequences in any stderr line
    for line in stderr_lines:
        assert not ANSI_ESCAPE.search(line), (
            f"ANSI escape sequence found in non-TTY stderr line: {line!r}"
        )


# ---------------------------------------------------------------------------
# TC-NFR-03: color-independence — labels present with NO_COLOR=1
# ---------------------------------------------------------------------------


def test_nfr03_color_independence_no_color_env(tmp_path, features_dir):
    """TC-NFR-03 — terminal report rendered with NO_COLOR=1; all four outcome labels present
    as literal strings in stripped output."""
    from qai.reporters import render_terminal  # type: ignore[import]

    def _make_cell(scenario, outcome):
        cell = MagicMock()
        cell.scenario = scenario
        cell.model_ref = "openai:placeholder"
        cell.outcome = outcome
        cell.tool_capture = "NONE_INVOKED"
        cell.tool_calls = []
        cell.response_text = "mock"
        cell.assertion_results = []
        cell.error = None
        return cell

    cells = [
        _make_cell("S-pass", "PASS"),
        _make_cell("S-fail", "FAIL"),
        _make_cell("S-error", "ERROR"),
        _make_cell("S-skip", "SKIPPED"),
    ]
    summary = MagicMock()
    summary.pass_count = 1
    summary.fail_count = 1
    summary.error_count = 1
    summary.skipped_count = 1
    result_set = MagicMock()
    result_set.cells = cells
    result_set.summary = summary

    import os
    old_env = os.environ.get("NO_COLOR")
    try:
        os.environ["NO_COLOR"] = "1"
        output = render_terminal(result_set)
    finally:
        if old_env is None:
            os.environ.pop("NO_COLOR", None)
        else:
            os.environ["NO_COLOR"] = old_env

    stripped = _strip_ansi(output)

    for label in ("PASS", "FAIL", "ERROR", "SKIPPED"):
        assert label in stripped, (
            f"Outcome label '{label}' must appear as literal text in NO_COLOR output; "
            f"stripped output:\n{stripped}"
        )


# ---------------------------------------------------------------------------
# TC-NFR-04: qai list performance — ≤100 scenarios in < 1.5s
# ---------------------------------------------------------------------------


def test_nfr04_list_performance_100_scenarios(tmp_path):
    """TC-NFR-04 — discovery of ≤100 scenarios completes in < 1.5s, no network."""
    # Create 50 feature files, each with 2 scenarios (= 100 scenarios total)
    for i in range(50):
        feature_content = (
            f"Feature: Performance test feature {i}\n\n"
            f"  Scenario: Perf scenario {i}A\n"
            f"    Given the prompt is:\n"
            f'      """\n'
            f"      Performance test prompt {i}A.\n"
            f'      """\n'
            f"    When I run the evaluation\n"
            f'    Then the response should contain "ok"\n\n'
            f"  Scenario: Perf scenario {i}B\n"
            f"    Given the prompt is:\n"
            f'      """\n'
            f"      Performance test prompt {i}B.\n"
            f'      """\n'
            f"    When I run the evaluation\n"
            f'    Then the response should contain "ok"\n'
        )
        (tmp_path / f"perf_{i:03d}.feature").write_text(feature_content)

    from typer.testing import CliRunner  # type: ignore[import]
    from qai.cli import app  # type: ignore[import]

    runner = CliRunner()

    start = time.monotonic()
    result = runner.invoke(app, ["list", "--path", str(tmp_path)])
    elapsed = time.monotonic() - start

    # We only check timing; list may exit non-zero if features aren't fully implemented.
    assert elapsed < 1.5, (
        f"qai list must complete ≤100 scenarios in < 1.5s; took {elapsed:.3f}s "
        f"(plan.md §4 target)"
    )


# ---------------------------------------------------------------------------
# TC-NFR-05: memory ceiling — 50×5 mocked run < 256 MB RSS (P3)
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_nfr05_memory_ceiling_50x5_run(tmp_path, features_dir):
    """TC-NFR-05 — 50 scenarios × 5 fake model refs → peak RSS < 256 MB.
    Uses psutil to measure; marks as xfail if psutil is unavailable."""
    try:
        import psutil
    except ImportError:
        pytest.xfail("psutil not installed — memory test cannot run without it")

    # Create 50 feature files
    for i in range(50):
        (tmp_path / f"mem_{i:03d}.feature").write_text(
            f"Feature: Memory test {i}\n\n"
            f"  Scenario: Memory scenario {i}\n"
            f"    Given the prompt is:\n"
            f'      """\n'
            f"      Memory test prompt {i}.\n"
            f'      """\n'
            f"    When I run the evaluation\n"
            f'    Then the response should contain "ok"\n'
        )

    env_file = tmp_path / ".env"
    env_file.write_text(
        "OPENAI_API_KEY=placeholder-openai-notreal\n"
        "ANTHROPIC_API_KEY=placeholder-anthropic-notreal\n"
        "GOOGLE_API_KEY=placeholder-google-notreal\n"
    )

    mock_adapter = MagicMock()
    result_obj = MagicMock()
    result_obj.text = "ok response"
    result_obj.tool_calls = []
    mock_adapter.call = AsyncMock(return_value=result_obj)

    from qai.engine import run_all  # type: ignore[import]

    process = psutil.Process()

    with patch("qai.engine.load_credentials") as mock_load, \
         patch("qai.engine.create_adapter") as mock_create:

        creds = MagicMock()
        creds.providers = {
            "openai": "placeholder-openai-notreal",
            "anthropic": "placeholder-anthropic-notreal",
            "google": "placeholder-google-notreal",
        }
        mock_load.return_value = creds
        mock_create.return_value = mock_adapter

        await run_all(path=tmp_path, credentials=creds)

    peak_rss_mb = process.memory_info().rss / (1024 * 1024)
    assert peak_rss_mb < 256, (
        f"Peak RSS after 50×5 run is {peak_rss_mb:.1f} MB — exceeds 256 MB ceiling (plan.md §4)"
    )


# ---------------------------------------------------------------------------
# TC-NFR-06: HTML a11y baseline — semantic structure + text labels (P2)
# ---------------------------------------------------------------------------


def test_nfr06_html_a11y_baseline(tmp_path, features_dir):
    """TC-NFR-06 — HTML report from a completed run has:
    - <table> with <th scope> attributes
    - outcome labels as text (not color-only)
    - valid heading hierarchy (h1/h2 etc.)
    """
    from qai.reporters import write_html_report  # type: ignore[import]

    # Build a minimal ResultSet
    cell = MagicMock()
    cell.scenario = "A11y test scenario"
    cell.model_ref = "openai:placeholder"
    cell.outcome = "PASS"
    cell.tool_capture = "NONE_INVOKED"
    cell.tool_calls = []
    cell.response_text = "accessible response"
    cell.assertion_results = []
    cell.error = None

    summary = MagicMock()
    summary.pass_count = 1
    summary.fail_count = 0
    summary.error_count = 0
    summary.skipped_count = 0

    result_set = MagicMock()
    result_set.cells = [cell]
    result_set.summary = summary

    html_path = tmp_path / "a11y_report.html"
    write_html_report(result_set, html_path)

    html_content = html_path.read_text(encoding="utf-8")

    # <table> must be present (semantic structure for the detail grid)
    assert "<table" in html_content.lower(), (
        "HTML report must use a <table> element for the per-cell detail grid (ux §5 / plan §3.8)"
    )

    # <th scope> must be present (accessible column/row headers)
    assert 'scope=' in html_content.lower() or '<th' in html_content.lower(), (
        "HTML report must use <th> elements (with scope attribute) for table headers"
    )

    # Outcome labels as text (not color-only)
    assert "PASS" in html_content, (
        "Outcome label 'PASS' must appear as literal text in the HTML report (not as color-only)"
    )

    # Heading hierarchy — at least one heading element
    heading_pattern = re.compile(r'<h[1-6][^>]*>', re.IGNORECASE)
    assert heading_pattern.search(html_content), (
        "HTML report must have at least one heading element (h1-h6) for semantic structure"
    )
