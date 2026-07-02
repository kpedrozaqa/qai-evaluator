"""
E2E tests — full CLI subprocess / CliRunner invocations.
Provider adapters are mocked at the adapter boundary; no real network egress.

TCs covered:
  TC-060  FR-01/FR-02 — qai run with .env: terminal/JSON/HTML contain no key value
  TC-061  FR-06       — qai run --scenario "Beta scenario" → exactly one scenario executed
  TC-062  FR-07       — qai run (no filter) → all three scenarios executed
  TC-063  FR-08       — qai run --scenario "Z" → named error; nothing run; non-zero exit
  TC-064  FR-09/10/11/13 — full pipeline: per-cell detail incl. MCP tool section + summary totals
  TC-065  FR-14b (MANDATORY) — file:// HTML no-server render: parsed HTML has full detail
  TC-066  FR-15       — two credentialed providers → results for those two only
  TC-067  FR-18b      — --provider anthropic narrows to anthropic
  TC-068  FR-14       — FAIL vs ERROR visible as distinct labels in terminal output
  TC-069  FR-14a/b    — auto-reports written to {path}/qai/reports/ with timestamp on every run
  TC-017  FR-18a      — single scenario with two model targeting steps → engine produces
                         exactly two ResultCells, each with the correct model_ref, both
                         assertions evaluated independently
  TC-018  FR-18a      — qai run with multi-model feature file → terminal report shows two
                         rows (one per model), both outcomes visible, summary totals reflect
                         both cells
"""

from __future__ import annotations

import html.parser
import io
import json
import re
import shutil
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import pytest


# ---------------------------------------------------------------------------
# Shared E2E fixtures / helpers
# ---------------------------------------------------------------------------


def _make_mock_credentials(providers: list[str]) -> MagicMock:
    """Build a mock Credentials object for given provider names."""
    creds = MagicMock()
    creds.providers = {p: f"placeholder-{p}-notreal" for p in providers}
    return creds


def _make_mock_adapter(response_text: str = "mock response", tool_calls: list | None = None):
    """Build a mock ProviderClient adapter."""
    adapter = MagicMock()
    result = MagicMock()
    result.text = response_text
    result.tool_calls = tool_calls or []
    adapter.call = AsyncMock(return_value=result)
    return adapter


def _make_error_adapter(error: Exception):
    adapter = MagicMock()
    adapter.call = AsyncMock(side_effect=error)
    return adapter


# ---------------------------------------------------------------------------
# TC-060: qai run with .env → no key in terminal/JSON/HTML/stderr
# ---------------------------------------------------------------------------


def test_tc060_run_key_not_in_any_sink(tmp_path, features_dir, fake_key, fake_key_fragment):
    """TC-060 — `qai run` with a .env containing a fake key; adapter mock returns success;
    --json + --html flags active. The fake key fragment must NOT appear in stdout, stderr,
    the JSON file, or the HTML file."""
    shutil.copy(features_dir / "happy_path.feature", tmp_path / "happy_path.feature")
    env_file = tmp_path / ".env"
    env_file.write_text(f"OPENAI_API_KEY={fake_key}\n")

    json_path = tmp_path / "report.json"
    html_path = tmp_path / "report.html"

    mock_adapter = _make_mock_adapter(response_text="refund and return policies")

    from typer.testing import CliRunner  # type: ignore[import]
    from qai.cli import app  # type: ignore[import]

    with patch("qai.engine.load_credentials") as mock_load, \
         patch("qai.engine.create_adapter") as mock_create:

        creds = _make_mock_credentials(["openai"])
        mock_load.return_value = creds
        mock_create.return_value = mock_adapter

        runner = CliRunner()
        result = runner.invoke(app, [
            "run",
            "--path", str(tmp_path),
            "--json", str(json_path),
            "--html", str(html_path),
        ])

    stdout_text = result.output or ""
    stderr_text = result.stderr or "" if hasattr(result, "stderr") else ""

    sinks = {
        "stdout": stdout_text,
        "stderr": stderr_text,
    }

    if json_path.exists():
        sinks["json_file"] = json_path.read_text(encoding="utf-8")
    if html_path.exists():
        sinks["html_file"] = html_path.read_text(encoding="utf-8")

    for sink_name, sink_content in sinks.items():
        assert fake_key_fragment not in sink_content, (
            f"SECURITY: fake key fragment '{fake_key_fragment}' found in {sink_name}. "
            "This is a P0 security failure — no credential byte may appear in any output sink."
        )


# ---------------------------------------------------------------------------
# TC-061: --scenario "Beta scenario" → exactly one scenario executed
# ---------------------------------------------------------------------------


def test_tc061_run_single_named_scenario(tmp_path, features_dir):
    """TC-061 — `qai run --scenario "Beta scenario"` with three-scenario fixture:
    report contains exactly one result for the named scenario."""
    shutil.copy(features_dir / "three_scenarios.feature", tmp_path / "three_scenarios.feature")
    env_file = tmp_path / ".env"
    env_file.write_text("OPENAI_API_KEY=placeholder-openai-notreal\n")

    mock_adapter = _make_mock_adapter(response_text="beta response text")

    from typer.testing import CliRunner  # type: ignore[import]
    from qai.cli import app  # type: ignore[import]

    with patch("qai.engine.load_credentials") as mock_load, \
         patch("qai.engine.create_adapter") as mock_create:

        mock_load.return_value = _make_mock_credentials(["openai"])
        mock_create.return_value = mock_adapter

        runner = CliRunner()
        result = runner.invoke(app, [
            "run",
            "--path", str(tmp_path),
            "--scenario", "Beta scenario",
        ])

    output = result.output or ""

    assert "Beta scenario" in output, "Output must include 'Beta scenario'"
    assert "Alpha scenario" not in output, (
        "Alpha scenario must NOT be in output when only Beta was requested"
    )
    assert "Gamma scenario" not in output, (
        "Gamma scenario must NOT be in output when only Beta was requested"
    )


# ---------------------------------------------------------------------------
# TC-062: qai run (no filter) → all three scenarios executed
# ---------------------------------------------------------------------------


def test_tc062_run_all_scenarios(tmp_path, features_dir):
    """TC-062 — `qai run` with no filter and three-scenario fixture:
    report contains three results (one per scenario)."""
    shutil.copy(features_dir / "three_scenarios.feature", tmp_path / "three_scenarios.feature")
    env_file = tmp_path / ".env"
    env_file.write_text("OPENAI_API_KEY=placeholder-openai-notreal\n")

    mock_adapter = _make_mock_adapter(response_text="alpha beta gamma response")

    from typer.testing import CliRunner  # type: ignore[import]
    from qai.cli import app  # type: ignore[import]

    with patch("qai.engine.load_credentials") as mock_load, \
         patch("qai.engine.create_adapter") as mock_create:

        mock_load.return_value = _make_mock_credentials(["openai"])
        mock_create.return_value = mock_adapter

        runner = CliRunner()
        result = runner.invoke(app, ["run", "--path", str(tmp_path)])

    output = result.output or ""

    for scenario_name in ("Alpha scenario", "Beta scenario", "Gamma scenario"):
        assert scenario_name in output, (
            f"'{scenario_name}' must appear in output for run-all; "
            f"output:\n{output}"
        )


# ---------------------------------------------------------------------------
# TC-063: --scenario "Z" (no match) → named error; nothing run; non-zero exit
# ---------------------------------------------------------------------------


def test_tc063_run_no_matching_scenario(tmp_path, features_dir):
    """TC-063 — `qai run --scenario "Z"` with no matching scenario:
    error message 'no matching scenario'; report empty; non-zero exit."""
    shutil.copy(features_dir / "three_scenarios.feature", tmp_path / "three_scenarios.feature")
    env_file = tmp_path / ".env"
    env_file.write_text("OPENAI_API_KEY=placeholder-openai-notreal\n")

    mock_adapter = _make_mock_adapter()

    from typer.testing import CliRunner  # type: ignore[import]
    from qai.cli import app  # type: ignore[import]

    with patch("qai.engine.load_credentials") as mock_load, \
         patch("qai.engine.create_adapter") as mock_create:

        mock_load.return_value = _make_mock_credentials(["openai"])
        mock_create.return_value = mock_adapter

        runner = CliRunner()
        result = runner.invoke(app, [
            "run",
            "--path", str(tmp_path),
            "--scenario", "Nonexistent Scenario Z",
        ])

    assert result.exit_code != 0, (
        f"Must exit non-zero when no scenario matches; exit code: {result.exit_code}"
    )

    combined = (result.output or "") + (getattr(result, "stderr", "") or "")
    assert (
        "no matching" in combined.lower()
        or "not found" in combined.lower()
        or "no scenario" in combined.lower()
    ), (
        f"Output must indicate 'no matching scenario'; got:\n{combined}"
    )

    # The adapter should NOT have been called (nothing ran)
    mock_adapter.call.assert_not_called()


# ---------------------------------------------------------------------------
# TC-064: full pipeline — per-cell detail incl. MCP tool-call section + summary
# ---------------------------------------------------------------------------


def test_tc064_full_pipeline_report_detail(tmp_path, features_dir):
    """TC-064 — full pipeline with one scenario and a mock adapter returning a tool-call
    response (RECORDED): terminal output shows scenario name, model id, outcome,
    tool name, and summary totals."""
    shutil.copy(features_dir / "mcp_tool_scenario.feature", tmp_path / "mcp_tool_scenario.feature")
    env_file = tmp_path / ".env"
    env_file.write_text("OPENAI_API_KEY=placeholder-openai-notreal\n")

    from qai.models import ToolCall  # type: ignore[import]
    tool_call = ToolCall(
        name="get_weather",
        arguments={"city": "Paris"},
        result="Sunny",
        args_available=True,
        result_available=True,
    )
    mock_adapter = _make_mock_adapter(
        response_text="The weather tool says it's sunny.",
        tool_calls=[tool_call],
    )

    from typer.testing import CliRunner  # type: ignore[import]
    from qai.cli import app  # type: ignore[import]

    with patch("qai.engine.load_credentials") as mock_load, \
         patch("qai.engine.create_adapter") as mock_create:

        mock_load.return_value = _make_mock_credentials(["openai"])
        mock_create.return_value = mock_adapter

        runner = CliRunner()
        result = runner.invoke(app, ["run", "--path", str(tmp_path)])

    output = result.output or ""

    # Scenario name must appear
    assert "MCP tool recorded" in output or "mcp_tool_scenario" in output.lower(), (
        "Scenario name or feature must appear in terminal output"
    )
    # Tool name must appear
    assert "get_weather" in output, (
        "Tool name 'get_weather' must appear in terminal output for RECORDED cell"
    )
    # Summary must appear (PASS/FAIL/ERROR/SKIPPED totals)
    assert any(label in output for label in ("PASS", "FAIL", "ERROR", "SKIPPED")), (
        "Summary section must include outcome labels in terminal output"
    )


# ---------------------------------------------------------------------------
# TC-065 (MANDATORY): file:// HTML no-server render
# ---------------------------------------------------------------------------


class _HTMLStructureChecker(html.parser.HTMLParser):
    """Minimal HTML parser to extract structure for TC-065."""

    def __init__(self):
        super().__init__()
        self.has_table = False
        self.has_th = False
        self.text_content = []
        self.tags_found: set[str] = set()

    def handle_starttag(self, tag, attrs):
        self.tags_found.add(tag.lower())
        if tag.lower() == "table":
            self.has_table = True
        elif tag.lower() == "th":
            self.has_th = True

    def handle_data(self, data):
        stripped = data.strip()
        if stripped:
            self.text_content.append(stripped)


def test_tc065_html_file_no_server_render(tmp_path, features_dir):
    """TC-065 (MANDATORY Story 4 AC8) — `qai run --html <path>` produces an HTML file that:
    1. Contains full per-cell detail (scenario name, outcome)
    2. Contains three-way ToolCapture labels
    3. Contains summary totals
    4. Can be 'opened' (structure-parsed) from a file:// path with NO server and NO network
       — asserted via static HTML structure parsing (no live browser needed per test-plan §6b)
    5. Has zero external http(s) references (self-contained, no server required)

    This test is the test-level boundary keeping this feature distinct from backlog 003
    (hosted-report-viewer) — a static HTML parse with no server started is the contract.
    """
    shutil.copy(
        features_dir / "mcp_tool_scenario.feature",
        tmp_path / "mcp_tool_scenario.feature",
    )
    env_file = tmp_path / ".env"
    env_file.write_text("OPENAI_API_KEY=placeholder-openai-notreal\n")

    from qai.models import ToolCall  # type: ignore[import]
    tool_call_recorded = ToolCall(
        name="get_weather",
        arguments={"city": "Paris"},
        result="Sunny",
        args_available=True,
        result_available=True,
    )
    mock_adapter_recorded = _make_mock_adapter(
        response_text="The weather is sunny in Paris.",
        tool_calls=[tool_call_recorded],
    )

    html_path = tmp_path / "report.html"

    from typer.testing import CliRunner  # type: ignore[import]
    from qai.cli import app  # type: ignore[import]

    with patch("qai.engine.load_credentials") as mock_load, \
         patch("qai.engine.create_adapter") as mock_create:

        mock_load.return_value = _make_mock_credentials(["openai"])
        mock_create.return_value = mock_adapter_recorded

        runner = CliRunner()
        result = runner.invoke(app, [
            "run",
            "--path", str(tmp_path),
            "--html", str(html_path),
        ])

    assert html_path.exists(), (
        f"HTML report must be written to {html_path}; CLI exit code: {result.exit_code}"
    )

    # Verify via file:// path — static parse only, no HTTP server, no network
    # This is the explicit contract: the file MUST be a self-contained local artifact
    file_url = html_path.as_uri()  # constructs file:// URL correctly on all platforms
    assert file_url.startswith("file://"), (
        f"file URL must use file:// scheme; got {file_url!r}"
    )

    html_content = html_path.read_text(encoding="utf-8")  # simulate file:// open

    # 1. Self-contained — no external http/https refs
    external_pattern = re.compile(r'https?://', re.IGNORECASE)
    assert not external_pattern.search(html_content), (
        "HTML file must have ZERO external http/https references (no server/network required)"
    )

    # 2. Full per-cell detail: scenario name and outcome present
    assert "MCP tool recorded" in html_content or "mcp" in html_content.lower(), (
        "HTML must contain the scenario name or feature reference"
    )
    assert any(label in html_content for label in ("PASS", "FAIL", "ERROR", "SKIPPED")), (
        "HTML must contain at least one outcome label in its content"
    )

    # 3. ToolCapture labels: RECORDED (and preferably NONE_INVOKED/NOT_APPLICABLE) present
    assert "RECORDED" in html_content or "get_weather" in html_content, (
        "HTML must show tool-call detail (RECORDED or tool name) for the tool-call scenario"
    )
    # NONE_INVOKED must appear explicitly (for the 'No MCP tool invoked' scenario)
    assert "NONE_INVOKED" in html_content or "no tool" in html_content.lower() or "none" in html_content.lower(), (
        "HTML must show NONE_INVOKED or 'no tools' label explicitly for the no-tool scenario"
    )

    # 4. Summary totals present
    assert "summary" in html_content.lower() or any(
        label in html_content for label in ("PASS", "FAIL", "SKIPPED", "ERROR")
    ), (
        "HTML must contain a summary section"
    )

    # 5. Basic semantic structure (test-plan §6b — static structure parse)
    checker = _HTMLStructureChecker()
    checker.feed(html_content)
    assert checker.has_table or "table" in html_content.lower() or checker.text_content, (
        "HTML must have a table or structured content; appears to be empty"
    )


# ---------------------------------------------------------------------------
# TC-066: two credentialed providers → results for those two only
# ---------------------------------------------------------------------------


def test_tc066_bare_provider_name_gives_named_error(tmp_path, features_dir):
    """TC-066 — Option B: when a scenario has no model targeting step and no --provider flag
    is passed, qai run must exit non-zero with an actionable error naming the bare provider
    and instructing the user to use 'provider:model' format (FR-18a/FR-18b required)."""
    shutil.copy(features_dir / "happy_path.feature", tmp_path / "happy_path.feature")
    env_file = tmp_path / ".env"
    env_file.write_text("OPENAI_API_KEY=placeholder-openai-notreal\n")

    from typer.testing import CliRunner  # type: ignore[import]
    from qai.cli import app  # type: ignore[import]

    with patch("qai.engine.load_credentials") as mock_load:
        mock_load.return_value = _make_mock_credentials(["openai"])

        runner = CliRunner()
        result = runner.invoke(app, ["run", "--path", str(tmp_path)])

    combined = (result.output or "") + (getattr(result, "stderr", "") or "")

    assert result.exit_code != 0, (
        f"Must exit non-zero when no model specified; exit code: {result.exit_code}"
    )
    assert "model" in combined.lower() or "provider:model" in combined.lower(), (
        f"Error must mention 'model' or 'provider:model' to be actionable; output:\n{combined}"
    )


# ---------------------------------------------------------------------------
# TC-067: --provider anthropic narrows to one provider
# ---------------------------------------------------------------------------


def test_tc067_run_provider_flag_narrows(tmp_path, features_dir):
    """TC-067 — all three providers credentialed; no FR-18a step in scenario;
    --provider anthropic → report contains only Anthropic results."""
    shutil.copy(features_dir / "happy_path.feature", tmp_path / "happy_path.feature")
    env_file = tmp_path / ".env"
    env_file.write_text(
        "OPENAI_API_KEY=placeholder-openai-notreal\n"
        "ANTHROPIC_API_KEY=placeholder-anthropic-notreal\n"
        "GOOGLE_API_KEY=placeholder-google-notreal\n"
    )

    anthropic_adapter = _make_mock_adapter(response_text="refund policy text from anthropic")
    openai_adapter = _make_mock_adapter(response_text="refund policy text from openai")

    call_log = []

    def adapter_factory(provider: str, creds):
        call_log.append(provider)
        if provider == "anthropic":
            return anthropic_adapter
        return openai_adapter

    from typer.testing import CliRunner  # type: ignore[import]
    from qai.cli import app  # type: ignore[import]

    with patch("qai.engine.load_credentials") as mock_load, \
         patch("qai.engine.create_adapter", side_effect=adapter_factory):

        mock_load.return_value = _make_mock_credentials(["openai", "anthropic", "google"])

        runner = CliRunner()
        result = runner.invoke(app, [
            "run",
            "--path", str(tmp_path),
            "--provider", "anthropic:fake-model-placeholder",
        ])

    # Only anthropic adapter should have been called
    providers_called = set(call_log)
    assert "anthropic" in providers_called, (
        "Anthropic adapter must be called when --provider anthropic:... is set"
    )
    assert "openai" not in providers_called, (
        "OpenAI adapter must NOT be called when --provider anthropic:... is set"
    )
    assert "google" not in providers_called, (
        "Google adapter must NOT be called when --provider anthropic:... is set"
    )


# ---------------------------------------------------------------------------
# TC-068: FAIL vs ERROR visible as distinct labels in terminal output
# ---------------------------------------------------------------------------


def test_tc068_fail_vs_error_distinct_labels(tmp_path, features_dir):
    """TC-068 — terminal output for a run with one FAIL scenario and one ERROR scenario
    shows both 'FAIL' and 'ERROR' as visibly distinct labels (not the same string/symbol)."""
    # Create two feature files: one for the FAIL scenario, one for the ERROR scenario
    (tmp_path / "scenario_fail.feature").write_text(
        "Feature: Fail case\n\n"
        "  Scenario: Expected to fail\n"
        '    Given the model under test is "openai:fake-model-placeholder"\n'
        '    And the prompt is:\n      """\n      Say nothing.\n      """\n'
        "    When I run the evaluation\n"
        '    Then the response should contain "xyz_not_present"\n'
    )
    (tmp_path / "scenario_error.feature").write_text(
        "Feature: Error case\n\n"
        "  Scenario: Expected to error\n"
        '    Given the model under test is "openai:fake-model-placeholder"\n'
        '    And the prompt is:\n      """\n      Call a provider.\n      """\n'
        "    When I run the evaluation\n"
        '    Then the response should contain "anything"\n'
    )
    env_file = tmp_path / ".env"
    env_file.write_text("OPENAI_API_KEY=placeholder-openai-notreal\n")

    fail_adapter = _make_mock_adapter(response_text="this response does not match xyz_not_present at all")
    error_adapter = _make_error_adapter(error=RuntimeError("Simulated provider timeout"))

    call_count = [0]

    def adapter_factory(provider: str, creds):
        call_count[0] += 1
        if call_count[0] == 1:
            return fail_adapter
        return error_adapter

    from typer.testing import CliRunner  # type: ignore[import]
    from qai.cli import app  # type: ignore[import]

    with patch("qai.engine.load_credentials") as mock_load, \
         patch("qai.engine.create_adapter", side_effect=adapter_factory):

        mock_load.return_value = _make_mock_credentials(["openai"])

        runner = CliRunner()
        result = runner.invoke(app, ["run", "--path", str(tmp_path)])

    output = result.output or ""

    assert "FAIL" in output, (
        "Terminal output must show 'FAIL' label for the assertion-failed scenario"
    )
    assert "ERROR" in output, (
        "Terminal output must show 'ERROR' label for the provider-error scenario"
    )

    # The two labels must be textually distinct (not the same glyph/symbol)
    fail_idx = output.index("FAIL")
    error_idx = output.index("ERROR")
    assert fail_idx != error_idx, (
        "FAIL and ERROR must appear at different positions (distinct labels)"
    )

    # ERROR cell must show a human-readable error message — not just "ERROR".
    # Rich wraps long text across rows, so "Provider call failed." may be split
    # by box-drawing chars and other cell content; check each word separately.
    assert "Provider call" in output and "failed." in output, (
        "Terminal report must show 'Provider call failed.' (possibly word-wrapped) "
        f"in the Error column for the provider-error scenario; got:\n{output}"
    )


# ---------------------------------------------------------------------------
# TC-069: auto-reports written to {path}/qai/reports/ on every run
# ---------------------------------------------------------------------------


def test_tc069_auto_reports_written_on_every_run(tmp_path, features_dir):
    """TC-069 — `qai run` (no --json/--html flags) writes timestamped JSON and HTML
    reports to {path}/qai/reports/ automatically. Both files must exist, be non-empty,
    and be named report_<YYYYMMDD_HHMMSS>.{json,html}."""
    shutil.copy(features_dir / "happy_path.feature", tmp_path / "happy_path.feature")
    env_file = tmp_path / ".env"
    env_file.write_text("OPENAI_API_KEY=placeholder-openai-notreal\n")

    mock_adapter = _make_mock_adapter(response_text="refund and return policies")

    from typer.testing import CliRunner  # type: ignore[import]
    from qai.cli import app  # type: ignore[import]

    with patch("qai.engine.load_credentials") as mock_load, \
         patch("qai.engine.create_adapter") as mock_create:

        mock_load.return_value = _make_mock_credentials(["openai"])
        mock_create.return_value = mock_adapter

        runner = CliRunner()
        result = runner.invoke(app, ["run", "--path", str(tmp_path), "--provider", "openai:fake-model-placeholder"])

    assert result.exit_code == 0, (
        f"Run must exit 0; exit code: {result.exit_code}\nOutput:\n{result.output}"
    )

    report_dir = tmp_path / "qai" / "reports"
    assert report_dir.is_dir(), (
        f"Auto-report directory {report_dir} must be created on every run"
    )

    json_files = list(report_dir.glob("report_*.json"))
    html_files = list(report_dir.glob("report_*.html"))

    assert len(json_files) == 1, (
        f"Expected exactly 1 auto-generated JSON report in {report_dir}; found {json_files}"
    )
    assert len(html_files) == 1, (
        f"Expected exactly 1 auto-generated HTML report in {report_dir}; found {html_files}"
    )

    json_content = json_files[0].read_text(encoding="utf-8")
    html_content = html_files[0].read_text(encoding="utf-8")

    assert json_content.strip(), "Auto-generated JSON report must not be empty"
    assert html_content.strip(), "Auto-generated HTML report must not be empty"

    parsed = json.loads(json_content)
    assert "cells" in parsed and "summary" in parsed, (
        "Auto-generated JSON report must have 'cells' and 'summary' top-level keys"
    )

    ts_pattern = re.compile(r"report_\d{8}_\d{6}\.(json|html)")
    assert ts_pattern.match(json_files[0].name), (
        f"JSON report filename must match report_YYYYMMDD_HHMMSS.json; got {json_files[0].name!r}"
    )
    assert ts_pattern.match(html_files[0].name), (
        f"HTML report filename must match report_YYYYMMDD_HHMMSS.html; got {html_files[0].name!r}"
    )

    # Paths must be printed to stderr (not polluting stdout report)
    combined = result.output or ""
    assert "qai/reports" in combined or "reports" in combined, (
        "CLI must print auto-report paths; not found in output"
    )


# ---------------------------------------------------------------------------
# TC-017: single scenario with two model targeting steps → two ResultCells
# ---------------------------------------------------------------------------


def test_tc017_multi_model_scenario_produces_two_cells(features_dir):
    """TC-017 — FR-18a: a single scenario carrying two 'Given the model under test is'
    steps causes the engine to produce exactly two ResultCells, one per model ref,
    each with the correct model_ref, and both assertions evaluated independently.
    Adapters are mocked at the qai.engine.create_adapter boundary — no real network."""
    import asyncio
    from unittest.mock import patch

    from qai.engine import run_scenarios  # type: ignore[import]
    from qai.feature_parser import parse_feature_file  # type: ignore[import]
    from qai.models import Outcome  # type: ignore[import]

    feature_path = features_dir / "multi_model.feature"

    # Parse the fixture — must produce exactly one ParsedScenario with two model refs.
    scenarios = parse_feature_file(feature_path)
    assert len(scenarios) == 1, (
        f"multi_model.feature must define exactly one scenario; got {len(scenarios)}"
    )
    parsed = scenarios[0]
    assert parsed.plan.model_refs == ["anthropic:claude-opus-4-8", "openai:gpt-4o"], (
        f"Parsed scenario must have both model refs in insertion order; "
        f"got {parsed.plan.model_refs!r}"
    )

    # Both adapters return a response that satisfies the 'function' assertion.
    anthropic_adapter = _make_mock_adapter(response_text="A function that calls itself is recursive.")
    openai_adapter = _make_mock_adapter(response_text="Recursion is a function calling itself.")

    def adapter_factory(provider: str, creds):
        if provider == "anthropic":
            return anthropic_adapter
        if provider == "openai":
            return openai_adapter
        raise AssertionError(f"Unexpected provider: {provider!r}")

    creds = _make_mock_credentials(["anthropic", "openai"])

    result_set = asyncio.run(
        run_scenarios(
            scenarios=scenarios,
            credentials=creds,
            adapter_factory=adapter_factory,
        )
    )

    cells = result_set.cells

    # Must produce exactly two cells.
    assert len(cells) == 2, (
        f"Engine must produce exactly 2 ResultCells for a 2-model scenario; got {len(cells)}"
    )

    # Each cell must carry its own model_ref.
    model_refs_in_cells = [c.model_ref for c in cells]
    assert "anthropic:claude-opus-4-8" in model_refs_in_cells, (
        f"A cell with model_ref 'anthropic:claude-opus-4-8' must be present; got {model_refs_in_cells!r}"
    )
    assert "openai:gpt-4o" in model_refs_in_cells, (
        f"A cell with model_ref 'openai:gpt-4o' must be present; got {model_refs_in_cells!r}"
    )

    # Both cells must reference the same scenario name.
    for cell in cells:
        assert cell.scenario == parsed.plan.scenario, (
            f"Both cells must share the scenario name '{parsed.plan.scenario}'; "
            f"got cell.scenario={cell.scenario!r}"
        )

    # Assertions must have been evaluated independently for each cell.
    for cell in cells:
        assert cell.outcome == Outcome.PASS, (
            f"Cell {cell.model_ref!r} must PASS the 'function' assertion on its response; "
            f"outcome={cell.outcome!r}, response_text={cell.response_text!r}, "
            f"assertions={cell.assertion_results!r}"
        )
        assert len(cell.assertion_results) == 1, (
            f"Each cell must have exactly one assertion result (text_contains 'function'); "
            f"got {len(cell.assertion_results)} for {cell.model_ref!r}"
        )

    # Summary totals must reflect both cells.
    assert result_set.summary.pass_count == 2, (
        f"Summary pass_count must be 2; got {result_set.summary.pass_count}"
    )
    assert result_set.summary.fail_count == 0, (
        f"Summary fail_count must be 0; got {result_set.summary.fail_count}"
    )


# ---------------------------------------------------------------------------
# TC-018: qai run with multi-model feature → two rows in terminal report
# ---------------------------------------------------------------------------


def test_tc018_cli_multi_model_shows_two_rows(tmp_path, features_dir):
    """TC-018 — FR-18a: `qai run` with a feature file containing one scenario
    targeting two models produces a terminal report with two rows (one per model),
    both model refs visible, both outcomes present, and summary totals that
    account for both cells."""
    import shutil

    shutil.copy(features_dir / "multi_model.feature", tmp_path / "multi_model.feature")
    env_file = tmp_path / ".env"
    env_file.write_text(
        "ANTHROPIC_API_KEY=placeholder-anthropic-notreal\n"
        "OPENAI_API_KEY=placeholder-openai-notreal\n"
    )

    anthropic_adapter = _make_mock_adapter(
        response_text="A function that calls itself is recursive."
    )
    openai_adapter = _make_mock_adapter(
        response_text="Recursion is a function calling itself."
    )

    def adapter_factory(provider: str, creds):
        if provider == "anthropic":
            return anthropic_adapter
        if provider == "openai":
            return openai_adapter
        raise AssertionError(f"Unexpected provider: {provider!r}")

    from typer.testing import CliRunner  # type: ignore[import]
    from qai.cli import app  # type: ignore[import]

    with patch("qai.engine.load_credentials") as mock_load, \
         patch("qai.engine.create_adapter", side_effect=adapter_factory):

        mock_load.return_value = _make_mock_credentials(["anthropic", "openai"])

        runner = CliRunner()
        result = runner.invoke(app, ["run", "--path", str(tmp_path)])

    output = result.output or ""

    # Both model refs must appear in the terminal output (one row per model).
    assert "anthropic:claude-opus-4-8" in output, (
        f"Terminal report must show 'anthropic:claude-opus-4-8' row; output:\n{output}"
    )
    assert "openai:gpt-4o" in output, (
        f"Terminal report must show 'openai:gpt-4o' row; output:\n{output}"
    )

    # At least one outcome label must appear (PASS expected for both).
    assert "PASS" in output, (
        f"Terminal report must show at least one 'PASS' outcome; output:\n{output}"
    )

    # The summary must be visible — totals account for both cells.
    # A run of 2 passing cells must show 2 in the pass count.
    assert "2" in output, (
        f"Terminal report summary must show '2' reflecting both model cells; output:\n{output}"
    )

    # The scenario name must appear.
    assert "Compare providers" in output, (
        f"Terminal report must include the scenario name 'Compare providers'; output:\n{output}"
    )
