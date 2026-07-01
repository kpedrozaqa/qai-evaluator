"""
Unit tests for the .env loader → Credentials domain object.

TCs covered:
  TC-001  FR-01/FR-02 — key present → Credentials populated; key never logged
  TC-002  FR-01       — missing key → provider absent; no crash
  TC-003  FR-02       — ResultCell built from adapter auth error never contains key fragment
"""

from __future__ import annotations

import io
import sys
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

# ---------------------------------------------------------------------------
# TC-001: key present → Credentials populated; key NOT in any output
# ---------------------------------------------------------------------------


def test_tc001_credentials_loaded_key_not_logged(tmp_path, fake_key, fake_key_fragment):
    """TC-001 — .env loader with one fake key: provider in credentialed set; key value
    never appears in stdout or stderr."""
    env_file = tmp_path / ".env"
    env_file.write_text(f"OPENAI_API_KEY={fake_key}\n")

    stdout_capture = io.StringIO()
    stderr_capture = io.StringIO()

    with patch("sys.stdout", stdout_capture), patch("sys.stderr", stderr_capture):
        # Import the real loader — raises NotImplementedError until developer implements it
        from qai.credentials import load_credentials  # type: ignore[import]

        creds = load_credentials(env_file)

    stdout_text = stdout_capture.getvalue()
    stderr_text = stderr_capture.getvalue()

    # The provider must appear in the credentialed set
    assert "openai" in creds.providers, (
        "Provider 'openai' should be in credentialed set after loading a key for it"
    )
    # The key value must NEVER appear in any output
    assert fake_key_fragment not in stdout_text, (
        f"Fake key fragment '{fake_key_fragment}' must not appear in stdout"
    )
    assert fake_key_fragment not in stderr_text, (
        f"Fake key fragment '{fake_key_fragment}' must not appear in stderr"
    )


# ---------------------------------------------------------------------------
# TC-002: missing key → provider absent; no exception
# ---------------------------------------------------------------------------


def test_tc002_missing_key_provider_absent(tmp_path):
    """TC-002 — .env with no key for Provider Y → provider absent from eligible set; no crash."""
    env_file = tmp_path / ".env"
    # Only ANTHROPIC key present — OpenAI is absent
    env_file.write_text("ANTHROPIC_API_KEY=placeholder-anthropic-notreal\n")

    from qai.credentials import load_credentials  # type: ignore[import]

    creds = load_credentials(env_file)

    assert "openai" not in creds.providers, (
        "Provider 'openai' must NOT be in credentialed set when no OPENAI_API_KEY is set"
    )
    assert "anthropic" in creds.providers, (
        "Provider 'anthropic' MUST be present since its key was in the .env"
    )


# ---------------------------------------------------------------------------
# TC-003: ResultCell built from auth-error adapter never contains key fragment
# ---------------------------------------------------------------------------


def test_tc003_result_cell_no_key_fragment(fake_key, fake_key_fragment):
    """TC-003 — when a mock adapter raises an auth error carrying the fake key in
    its message, the resulting ResultCell must not contain the key fragment in ANY field."""
    from qai.models import ResultCell, build_error_cell  # type: ignore[import]

    auth_error = Exception(f"Authentication failed: Authorization header contains {fake_key}")

    cell = build_error_cell(
        scenario="TC-003 scenario",
        model_ref="openai:placeholder",
        error=auth_error,
    )

    # Inspect every string-valued attribute of the cell
    for attr_name in dir(cell):
        if attr_name.startswith("_"):
            continue
        try:
            val = getattr(cell, attr_name)
        except Exception:
            continue
        if isinstance(val, str):
            assert fake_key_fragment not in val, (
                f"Fake key fragment found in ResultCell.{attr_name}: {val!r}"
            )
        elif isinstance(val, dict):
            stringified = str(val)
            assert fake_key_fragment not in stringified, (
                f"Fake key fragment found in ResultCell.{attr_name} dict: {stringified!r}"
            )
