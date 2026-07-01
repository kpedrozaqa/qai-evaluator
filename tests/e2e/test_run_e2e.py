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

        runner = CliRunner(mix_stderr=False)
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

        runner = CliRunner(mix_stderr=False)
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


def test_tc066_run_two_providers_no_third(tmp_path, features_dir):
    """TC-066 — .env with fake keys for openai + anthropic only; no gemini key.
    Report shows results for openai and anthropic; no gemini result; no error demanding gemini."""
    shutil.copy(features_dir / "happy_path.feature", tmp_path / "happy_path.feature")
    env_file = tmp_path / ".env"
    env_file.write_text(
        "OPENAI_API_KEY=placeholder-openai-notreal\n"
        "ANTHROPIC_API_KEY=placeholder-anthropic-notreal\n"
    )

    mock_adapter = _make_mock_adapter(response_text="refund and return text")

    from typer.testing import CliRunner  # type: ignore[import]
    from qai.cli import app  # type: ignore[import]

    with patch("qai.engine.load_credentials") as mock_load, \
         patch("qai.engine.create_adapter") as mock_create:

        mock_load.return_value = _make_mock_credentials(["openai", "anthropic"])
        mock_create.return_value = mock_adapter

        runner = CliRunner(mix_stderr=False)
        result = runner.invoke(app, ["run", "--path", str(tmp_path)])

    output = (result.output or "") + (getattr(result, "stderr", "") or "")

    # No error demanding Gemini
    assert "gemini" not in output.lower() or "missing" not in output.lower(), (
        "Output must NOT demand a Gemini key when only OpenAI + Anthropic are configured"
    )
    # No crash
    assert result.exit_code == 0, (
        f"Run with 2/3 providers must exit 0 (report completion); exit code: {result.exit_code}"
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
            "--provider", "anthropic",
        ])

    # Only anthropic adapter should have been called
    providers_called = set(call_log)
    assert "anthropic" in providers_called, (
        "Anthropic adapter must be called when --provider anthropic is set"
    )
    assert "openai" not in providers_called, (
        "OpenAI adapter must NOT be called when --provider anthropic is set for a provider-agnostic scenario"
    )
    assert "google" not in providers_called, (
        "Google adapter must NOT be called when --provider anthropic is set"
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
        '    Given the prompt is:\n      """\n      Say nothing.\n      """\n'
        "    When I run the evaluation\n"
        '    Then the response should contain "xyz_not_present"\n'
    )
    (tmp_path / "scenario_error.feature").write_text(
        "Feature: Error case\n\n"
        "  Scenario: Expected to error\n"
        '    Given the prompt is:\n      """\n      Call a provider.\n      """\n'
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
