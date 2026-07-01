"""
Integration tests for .env loader — real temp files, real I/O.

TCs covered:
  TC-045  FR-01/FR-02 — real temp .env with fake key → key in Credentials, NOT in any log output
"""

from __future__ import annotations

import io
from pathlib import Path
from unittest.mock import patch

import pytest


def test_tc045_env_loader_integration_key_not_in_output(tmp_path, fake_key, fake_key_fragment):
    """TC-045 — integration: real temp .env file with a fake key.
    After loading, the provider must appear in Credentials and the key fragment
    must not appear in stdout or stderr."""
    env_file = tmp_path / ".env"
    env_file.write_text(
        f"OPENAI_API_KEY={fake_key}\n"
        f"ANTHROPIC_API_KEY=placeholder-anthropic-notreal\n"
    )

    stdout_buf = io.StringIO()
    stderr_buf = io.StringIO()

    with patch("sys.stdout", stdout_buf), patch("sys.stderr", stderr_buf):
        from qai.credentials import load_credentials  # type: ignore[import]

        creds = load_credentials(env_file)

    stdout_text = stdout_buf.getvalue()
    stderr_text = stderr_buf.getvalue()

    assert "openai" in creds.providers, (
        "Provider 'openai' must be in credentialed set after loading its key"
    )
    assert "anthropic" in creds.providers, (
        "Provider 'anthropic' must be in credentialed set after loading its key"
    )

    for sink_name, sink_text in [("stdout", stdout_text), ("stderr", stderr_text)]:
        assert fake_key_fragment not in sink_text, (
            f"Fake key fragment must NOT appear in {sink_name}; "
            f"found in: {sink_text!r}"
        )
