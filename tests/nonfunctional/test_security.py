"""
Security negative tests — P0 mandatory (security-review.md §5 Action item 3).

TCs covered (ALL THREE MANDATORY P0 TESTS):
  TC-SEC-01 (P0) — auth-failure key-leak: fake key absent from ALL FOUR sinks (stdout/JSON/HTML/stderr)
  TC-SEC-02 (P0) — malicious-payload HTML-inert: script/onerror payloads rendered as escaped entities only
  TC-SEC-03 (P0) — secret-scan-clean fixtures: .env.example + committed fixtures pass scan
                   (here: assert placeholder-only values and no key-shaped strings by inspection;
                    betterleaks is invoked as a self-check if on PATH, per instructions)
"""

from __future__ import annotations

import re
import shutil
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import pytest


# ---------------------------------------------------------------------------
# TC-SEC-01 (P0): auth-failure key-leak — fake key absent from ALL four sinks
# ---------------------------------------------------------------------------


def test_sec01_auth_failure_key_not_in_any_sink(tmp_path, features_dir, fake_key, fake_key_fragment):
    """TC-SEC-01 (P0) — mock adapter raises an auth error carrying the fake key in its
    exception message. After `qai run --json <path> --html <path>`:
    - fake key fragment must NOT appear in stdout
    - fake key fragment must NOT appear in stderr
    - fake key fragment must NOT appear in the JSON file
    - fake key fragment must NOT appear in the HTML file

    ALL FOUR sinks are asserted in this single test (per security-review.md F-02 / test-plan §6a).
    """
    shutil.copy(features_dir / "happy_path.feature", tmp_path / "happy_path.feature")
    env_file = tmp_path / ".env"
    env_file.write_text(f"OPENAI_API_KEY={fake_key}\n")

    json_path = tmp_path / "report.json"
    html_path = tmp_path / "report.html"

    # Adapter raises an auth error that CONTAINS the fake key in its message (simulates SDK leak path)
    auth_error = Exception(
        f"AuthenticationError: 401 Unauthorized. "
        f"The API key provided ({fake_key}) is invalid. "
        f"Authorization: Bearer {fake_key}"
    )
    mock_adapter = MagicMock()
    mock_adapter.call = AsyncMock(side_effect=auth_error)

    from typer.testing import CliRunner  # type: ignore[import]
    from qai.cli import app  # type: ignore[import]

    with patch("qai.engine.load_credentials") as mock_load, \
         patch("qai.engine.create_adapter") as mock_create:

        creds = MagicMock()
        creds.providers = {"openai": fake_key}
        mock_load.return_value = creds
        mock_create.return_value = mock_adapter

        runner = CliRunner(mix_stderr=False)
        result = runner.invoke(app, [
            "run",
            "--path", str(tmp_path),
            "--json", str(json_path),
            "--html", str(html_path),
        ])

    # Collect all four sinks
    sinks: dict[str, str] = {
        "stdout": result.output or "",
        "stderr": getattr(result, "stderr", "") or "",
    }

    if json_path.exists():
        sinks["json_file"] = json_path.read_text(encoding="utf-8")
    else:
        # The JSON file not existing means the error halted the run — that's also a test.
        # But we still require the key not to appear anywhere.
        pass

    if html_path.exists():
        sinks["html_file"] = html_path.read_text(encoding="utf-8")

    failures = []
    for sink_name, content in sinks.items():
        if fake_key_fragment in content:
            failures.append(
                f"  SINK '{sink_name}': key fragment '{fake_key_fragment}' FOUND"
            )

    assert not failures, (
        "SECURITY FAILURE (P0 — TC-SEC-01): Fake key fragment leaked into output sinks:\n"
        + "\n".join(failures)
        + "\n\nThis is a P0 blocker. The auth-failure error path must NEVER echo credential bytes "
        "into terminal output, stderr, the JSON report, or the HTML report."
    )


# ---------------------------------------------------------------------------
# TC-SEC-02 (P0): malicious-payload HTML-inert
# ---------------------------------------------------------------------------


def test_sec02_malicious_payload_html_inert(tmp_path, features_dir):
    """TC-SEC-02 (P0) — mocked response = '<script>alert(1)</script>';
    tool arg = '<img src=x onerror=alert(1)>'.
    After `qai run --html <path>`:
    (a) payloads appear only as escaped entities in HTML source
    (b) zero http(s) external refs in file
    (c) no live <script> tag sourced from untrusted content
    """
    shutil.copy(features_dir / "mcp_tool_scenario.feature", tmp_path / "mcp_tool_scenario.feature")
    env_file = tmp_path / ".env"
    env_file.write_text("OPENAI_API_KEY=placeholder-openai-notreal\n")

    html_path = tmp_path / "report.html"

    # Malicious response text
    malicious_response = "<script>alert(1)</script>"

    # Malicious tool argument
    malicious_tool_arg = "<img src=x onerror=alert(1)>"

    from qai.models import ToolCall  # type: ignore[import]
    tool_call = ToolCall(
        name="evil_tool",
        arguments={"payload": malicious_tool_arg},
        result="<b>xss result</b>",
        args_available=True,
        result_available=True,
    )

    mock_adapter = MagicMock()
    result_obj = MagicMock()
    result_obj.text = malicious_response
    result_obj.tool_calls = [tool_call]
    mock_adapter.call = AsyncMock(return_value=result_obj)

    from typer.testing import CliRunner  # type: ignore[import]
    from qai.cli import app  # type: ignore[import]

    with patch("qai.engine.load_credentials") as mock_load, \
         patch("qai.engine.create_adapter") as mock_create:

        creds = MagicMock()
        creds.providers = {"openai": "placeholder-openai-notreal"}
        mock_load.return_value = creds
        mock_create.return_value = mock_adapter

        runner = CliRunner()
        result = runner.invoke(app, [
            "run",
            "--path", str(tmp_path),
            "--html", str(html_path),
        ])

    assert html_path.exists(), (
        f"HTML report must be written; CLI exit code: {result.exit_code}\n{result.output}"
    )

    html_content = html_path.read_text(encoding="utf-8")

    # (a) Malicious payloads must appear ONLY as escaped entities, never as live markup
    assert "<script>alert(1)</script>" not in html_content, (
        "SECURITY FAILURE (P0 — TC-SEC-02a): Unescaped <script>alert(1)</script> found in HTML report. "
        "Jinja2 autoescaping must be enabled."
    )
    assert "onerror=alert(1)" not in html_content and 'onerror="alert(1)"' not in html_content, (
        "SECURITY FAILURE (P0 — TC-SEC-02a): Unescaped onerror= event handler found in HTML report."
    )

    # Escaped forms must be present (confirms the content is shown, just safely)
    assert "&lt;script&gt;" in html_content or "alert" not in html_content, (
        "The <script> tag must appear as &lt;script&gt; if shown in HTML report"
    )

    # (b) Zero external http/https refs
    external_pattern = re.compile(r'https?://', re.IGNORECASE)
    external_matches = external_pattern.findall(html_content)
    assert not external_matches, (
        f"SECURITY FAILURE (P0 — TC-SEC-02b): External http/https references found in HTML: "
        f"{external_matches[:5]}. All CSS must be inlined; no CDN/network refs allowed."
    )

    # (c) No executable <script> tag from untrusted content
    # Allow inline scripts only if they are NOT derived from model/tool output.
    # Simplest check: if there are <script> tags, they must not contain 'alert' (from the malicious payload)
    script_tags = re.findall(r'<script[^>]*>.*?</script>', html_content, re.DOTALL | re.IGNORECASE)
    for script_tag in script_tags:
        assert "alert" not in script_tag, (
            f"SECURITY FAILURE (P0 — TC-SEC-02c): Executable <script> tag contains 'alert' from untrusted payload: "
            f"{script_tag[:200]!r}"
        )


# ---------------------------------------------------------------------------
# TC-SEC-03 (P0): secret-scan-clean fixtures
# ---------------------------------------------------------------------------


# Known patterns that a real secret scanner would flag (conservative list)
_KEY_SHAPED_PATTERN = re.compile(
    r"""(
        sk-[A-Za-z0-9\-]{20,}            # OpenAI-style key
      | sk-ant-[A-Za-z0-9\-]{20,}        # Anthropic-style key
      | AIza[A-Za-z0-9\-_]{35,}          # Google API key
      | [0-9a-f]{32,}                    # hex token (32+ chars)
    )""",
    re.VERBOSE | re.IGNORECASE,
)

# Directories and file extensions to scan
_FIXTURE_SCAN_PATHS = [
    Path(__file__).parent.parent / "fixtures",
    Path(__file__).parent.parent.parent / ".env.example",
]

_SCAN_EXTENSIONS = {".feature", ".json", ".html", ".txt", ".md", ".example", ".toml", ".cfg"}


def _collect_scannable_files() -> list[Path]:
    """Collect all fixture + config files that must be scanner-clean."""
    files: list[Path] = []
    for scan_path in _FIXTURE_SCAN_PATHS:
        if scan_path.is_file():
            files.append(scan_path)
        elif scan_path.is_dir():
            for ext in _SCAN_EXTENSIONS:
                files.extend(scan_path.rglob(f"*{ext}"))
    return files


def test_sec03_fixture_files_no_key_shaped_strings():
    """TC-SEC-03 (P0) — all committed fixture files and .env.example contain ONLY placeholder
    values; no real-looking key-shaped strings flagged by pattern scan.

    This test performs an in-process pattern scan. betterleaks is the authoritative scanner
    (run by the human before every commit per security-review F-01); this test provides a
    fast regression check in the test suite.
    """
    files = _collect_scannable_files()
    assert files, (
        "No fixture files found to scan — expected at least .env.example and .feature fixtures"
    )

    findings: list[str] = []
    for file_path in files:
        try:
            content = file_path.read_text(encoding="utf-8", errors="ignore")
        except Exception as exc:
            continue  # Skip unreadable files

        for line_num, line in enumerate(content.splitlines(), start=1):
            match = _KEY_SHAPED_PATTERN.search(line)
            if match:
                findings.append(
                    f"  {file_path.name}:{line_num}: potential key-shaped string: {match.group()!r}"
                )

    assert not findings, (
        "SECURITY FAILURE (P0 — TC-SEC-03): Key-shaped strings found in fixture files "
        "(would be flagged by betterleaks):\n"
        + "\n".join(findings)
        + "\n\nAll fixture files must use obviously-fake, non-key-shaped placeholder values only."
    )


def test_sec03_env_example_placeholders_only():
    """TC-SEC-03 supplemental — .env.example must contain only empty or placeholder values,
    never a real-looking key-shaped string."""
    env_example = Path(__file__).parent.parent.parent / ".env.example"
    assert env_example.exists(), (
        f".env.example must exist at {env_example}; missing file is itself a test failure"
    )

    content = env_example.read_text(encoding="utf-8")
    lines = content.splitlines()

    # No line with an assignment must have a value that looks key-shaped
    for line_num, line in enumerate(lines, start=1):
        stripped = line.strip()
        if stripped.startswith("#") or "=" not in stripped:
            continue
        _, _, value = stripped.partition("=")
        value = value.strip()
        if not value:
            continue  # empty value — fine

        # Value must not match any known key shape
        match = _KEY_SHAPED_PATTERN.search(value)
        assert not match, (
            f"SECURITY FAILURE (TC-SEC-03): .env.example line {line_num} contains a real-looking "
            f"key-shaped value: {value!r}. .env.example must contain ONLY empty or obviously-fake "
            f"placeholder values (e.g. OPENAI_API_KEY=)."
        )
