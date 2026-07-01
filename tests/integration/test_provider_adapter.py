"""
Integration tests for provider adapters — mocked SDK, missing credentials, zero-providers.

TCs covered:
  TC-049  FR-03       — mocked OpenAI adapter + missing credential → SKIPPED(MISSING_CREDENTIALS), no crash
  TC-050  FR-17       — zero providers → pre-flight FR-17 message; no model calls; non-zero exit
  TC-052  [OLLAMA-PENDING] — Ollama reachability-gated eligibility (deferred stub)
"""

from __future__ import annotations

from unittest.mock import MagicMock, patch, AsyncMock

import pytest


# ---------------------------------------------------------------------------
# TC-049: missing credential → SKIPPED(MISSING_CREDENTIALS), no exception propagated
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_tc049_missing_credential_yields_skipped():
    """TC-049 — Credentials with no OpenAI key + mocked adapter targeting OpenAI:
    ResultCell.outcome = SKIPPED, reason = MISSING_CREDENTIALS, no exception propagated."""
    from qai.models import Credentials, Outcome  # type: ignore[import]
    from qai.engine import run_single_cell  # type: ignore[import]

    # Credentials with no OpenAI key
    creds = MagicMock(spec=Credentials)
    creds.providers = {"anthropic": "placeholder-anthropic-notreal"}  # no openai

    mock_adapter = MagicMock()
    mock_adapter.call = AsyncMock(return_value=MagicMock(text="response", tool_calls=[]))

    scenario_plan = MagicMock()
    scenario_plan.scenario = "Missing credential scenario"
    scenario_plan.model_refs = ["openai:gpt-placeholder"]

    cell = await run_single_cell(
        plan=scenario_plan,
        model_ref="openai:gpt-placeholder",
        credentials=creds,
        adapter_factory=lambda provider, creds: mock_adapter,
    )

    assert cell.outcome == Outcome.SKIPPED, (
        f"Expected SKIPPED for missing credential; got {cell.outcome!r}"
    )
    reason = getattr(cell, "skip_reason", None) or getattr(cell, "error", None)
    reason_str = str(reason).upper() if reason else ""
    assert "MISSING_CREDENTIALS" in reason_str or "MISSING" in reason_str or "CREDENTIAL" in reason_str, (
        f"Skip reason must indicate MISSING_CREDENTIALS; got: {reason_str!r}"
    )
    # Adapter must NOT have been called
    mock_adapter.call.assert_not_called()


# ---------------------------------------------------------------------------
# TC-050: zero providers → pre-flight error; no model calls attempted
# ---------------------------------------------------------------------------


def test_tc050_zero_providers_preflight_message():
    """TC-050 — empty Credentials → pre-flight FR-17 message emitted; no ProviderClient.call()
    invoked; non-zero exit."""
    from typer.testing import CliRunner  # type: ignore[import]
    from qai.cli import app  # type: ignore[import]

    mock_adapter = MagicMock()

    with patch("qai.engine.load_credentials") as mock_load_creds, \
         patch("qai.engine.create_adapter") as mock_create_adapter:

        empty_creds = MagicMock()
        empty_creds.providers = {}
        mock_load_creds.return_value = empty_creds
        mock_create_adapter.return_value = mock_adapter

        runner = CliRunner(mix_stderr=False)
        result = runner.invoke(app, ["run"])

    assert result.exit_code != 0, (
        f"qai run with zero providers must exit non-zero; exit code: {result.exit_code}"
    )

    combined_output = (result.output or "") + (result.stderr or "")
    assert (
        "no provider" in combined_output.lower()
        or "no credentials" in combined_output.lower()
        or "zero" in combined_output.lower()
        or "configured" in combined_output.lower()
    ), (
        f"Pre-flight error must state that no providers are configured; "
        f"got:\n{combined_output}"
    )

    mock_adapter.call.assert_not_called()


# ---------------------------------------------------------------------------
# TC-052: OLLAMA-PENDING deferred stub
# ---------------------------------------------------------------------------


@pytest.mark.skip(
    reason=(
        "[OLLAMA-PENDING] Ollama reachability-gated eligibility test is deferred until "
        "the BA resolves the FR-15 non-credential availability nuance (plan.md §8 item 5). "
        "Do not implement until that decision is made. If Ollama is dropped from scope, "
        "delete this stub. If accepted, promote to the firm adapter matrix."
    )
)
def test_tc052_ollama_reachability_gated_eligibility():
    """TC-052 [OLLAMA-PENDING] — Ollama local endpoint reachability check governs eligibility.
    An unreachable Ollama endpoint results in Ollama being absent from the eligible set (not a crash),
    mirroring the missing-credential SKIPPED treatment for credentialed providers (FR-03/16).

    IMPLEMENTATION NOTE (when activated):
    - Set OLLAMA_HOST to an unreachable URL.
    - Invoke the engine with Ollama in the potentially-eligible set.
    - Assert: Ollama absent from resolved eligible set; no crash; no ERROR cell; no SKIPPED crash.
    - Also test: reachable endpoint → Ollama in eligible set.
    """
    pytest.skip("OLLAMA-PENDING — awaiting BA decision on FR-15 non-credential availability")
