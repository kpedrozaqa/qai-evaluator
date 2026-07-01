"""
Integration tests for `qai list` command — scenario discovery and validation.

TCs covered:
  TC-040  FR-04/FR-05 — valid .feature → one row per scenario + file path
  TC-041  FR-05       — malformed Gherkin → named parse error; non-zero exit
  TC-042  FR-04b      — both prompt-source modes in same scenario → authoring error at list time
  TC-043  FR-04b      — no prompt-source mode → authoring error at list time
  TC-044  AC-S2-3     — two scenarios with same name across two files → collision flagged
"""

from __future__ import annotations

import shutil
from pathlib import Path

import pytest


# ---------------------------------------------------------------------------
# TC-040: valid .feature file → rows per scenario + file path
# ---------------------------------------------------------------------------


def test_tc040_list_valid_feature_shows_scenarios(tmp_path, features_dir):
    """TC-040 — `qai list --path <dir>` with a valid two-scenario feature file outputs
    two rows, each containing the scenario name and file path."""
    # Copy happy_path.feature (2 scenarios) into tmp_path
    shutil.copy(features_dir / "happy_path.feature", tmp_path / "happy_path.feature")

    from typer.testing import CliRunner  # type: ignore[import]
    from qai.cli import app  # type: ignore[import]

    runner = CliRunner()
    result = runner.invoke(app, ["list", "--path", str(tmp_path)])

    assert result.exit_code == 0, (
        f"qai list should exit 0 for a valid feature file; "
        f"exit code: {result.exit_code}\noutput:\n{result.output}"
    )

    output = result.output
    # Two scenarios must appear
    assert "Check refund tone" in output, "'Check refund tone' scenario must appear in list output"
    assert "Confirm policy accuracy" in output, "'Confirm policy accuracy' scenario must appear in list output"

    # Each row must include a file path reference
    assert "happy_path.feature" in output, "File path must appear in list output"


# ---------------------------------------------------------------------------
# TC-041: malformed Gherkin → named parse error; non-zero exit
# ---------------------------------------------------------------------------


def test_tc041_list_malformed_feature_named_error(tmp_path, features_dir):
    """TC-041 — `qai list` with a malformed .feature file reports a named parse error
    identifying the file; exits non-zero; does not silently skip."""
    shutil.copy(features_dir / "malformed.feature", tmp_path / "malformed.feature")

    from typer.testing import CliRunner  # type: ignore[import]
    from qai.cli import app  # type: ignore[import]

    runner = CliRunner(mix_stderr=False)
    result = runner.invoke(app, ["list", "--path", str(tmp_path)])

    assert result.exit_code != 0, (
        f"qai list must exit non-zero for a malformed feature file; "
        f"exit code: {result.exit_code}"
    )

    combined_output = (result.output or "") + (result.stderr or "")
    assert "malformed.feature" in combined_output, (
        "Error output must name the malformed file"
    )
    # Must not silently skip (some error indication is required)
    assert "error" in combined_output.lower() or "parse" in combined_output.lower() or "invalid" in combined_output.lower(), (
        "Output must contain some form of parse/error indicator; "
        f"got:\n{combined_output}"
    )


# ---------------------------------------------------------------------------
# TC-042: both prompt-source modes → authoring error at list time
# ---------------------------------------------------------------------------


def test_tc042_list_both_prompt_sources_authoring_error(tmp_path, features_dir):
    """TC-042 — `qai list` with a scenario that has both inline + template steps reports
    an authoring error naming the scenario + file; exits non-zero; no model call attempted."""
    shutil.copy(features_dir / "both_prompt_sources.feature", tmp_path / "both_prompt_sources.feature")

    from typer.testing import CliRunner  # type: ignore[import]
    from qai.cli import app  # type: ignore[import]

    runner = CliRunner(mix_stderr=False)
    result = runner.invoke(app, ["list", "--path", str(tmp_path)])

    assert result.exit_code != 0, (
        f"qai list must exit non-zero for a scenario with both prompt sources; "
        f"exit code: {result.exit_code}"
    )

    combined_output = (result.output or "") + (result.stderr or "")
    assert "Ambiguous prompt" in combined_output or "both" in combined_output.lower() or "inline" in combined_output.lower(), (
        "Error must reference the conflicting prompt-source steps"
    )
    assert "both_prompt_sources.feature" in combined_output, (
        "Error must name the feature file"
    )


# ---------------------------------------------------------------------------
# TC-043: no prompt-source mode → authoring error at list time
# ---------------------------------------------------------------------------


def test_tc043_list_no_prompt_source_authoring_error(tmp_path, features_dir):
    """TC-043 — `qai list` with a scenario that has NO prompt-source step reports
    an authoring error naming the scenario + file; exits non-zero; no model call attempted."""
    shutil.copy(features_dir / "no_prompt_source.feature", tmp_path / "no_prompt_source.feature")

    from typer.testing import CliRunner  # type: ignore[import]
    from qai.cli import app  # type: ignore[import]

    runner = CliRunner(mix_stderr=False)
    result = runner.invoke(app, ["list", "--path", str(tmp_path)])

    assert result.exit_code != 0, (
        f"qai list must exit non-zero for a scenario with no prompt source; "
        f"exit code: {result.exit_code}"
    )

    combined_output = (result.output or "") + (result.stderr or "")
    assert "no_prompt_source.feature" in combined_output, (
        "Error must name the feature file"
    )
    assert "No prompt source" in combined_output or "no prompt" in combined_output.lower() or "missing" in combined_output.lower(), (
        "Error must indicate that no prompt source was found"
    )


# ---------------------------------------------------------------------------
# TC-044: two scenarios with same name across two files → collision flagged
# ---------------------------------------------------------------------------


def test_tc044_list_name_collision_flagged(tmp_path, features_dir):
    """TC-044 — two .feature files each with a scenario named 'Check tone' → both shown
    OR collision error; neither silently dropped."""
    shutil.copy(features_dir / "collision_a.feature", tmp_path / "collision_a.feature")
    shutil.copy(features_dir / "collision_b.feature", tmp_path / "collision_b.feature")

    from typer.testing import CliRunner  # type: ignore[import]
    from qai.cli import app  # type: ignore[import]

    runner = CliRunner(mix_stderr=False)
    result = runner.invoke(app, ["list", "--path", str(tmp_path)])

    combined_output = (result.output or "") + (result.stderr or "")

    # Either: both scenarios are shown (disambiguation) OR a collision error is raised
    both_shown = combined_output.count("Check tone") >= 2
    collision_flagged = (
        "collision" in combined_output.lower()
        or "duplicate" in combined_output.lower()
        or "same name" in combined_output.lower()
        or "ambiguous" in combined_output.lower()
    )

    assert both_shown or collision_flagged, (
        "Both scenarios named 'Check tone' must either both appear in output OR a collision "
        f"error must be raised; neither happened.\nOutput:\n{combined_output}"
    )
