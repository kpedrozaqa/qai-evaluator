"""
Unit tests for provider/model precedence resolution (FR-18a > FR-18b > FR-15).

TCs covered:
  TC-010  FR-18 — per-scenario step (FR-18a) wins over --provider flag (FR-18b)
  TC-011  FR-18 — --provider flag (FR-18b) wins over floor (FR-15) when no FR-18a step
  TC-012  FR-18/FR-15 — floor used when neither FR-18a nor FR-18b applies
  TC-013  FR-19 — credential-shaped string rejected as provider name → ValueError
"""

from __future__ import annotations

import pytest


# ---------------------------------------------------------------------------
# TC-010: FR-18a per-scenario step wins over FR-18b flag
# ---------------------------------------------------------------------------


def test_tc010_scenario_targeting_wins_over_flag(fake_key):
    """TC-010 — when a scenario has an FR-18a ModelRef step AND a --provider flag is set,
    the resolved set equals the scenario's ModelRef (flag is ignored for that scenario)."""
    from qai.resolution import resolve_providers  # type: ignore[import]

    scenario_model_refs = ["anthropic:claude-placeholder"]
    flag_provider = "openai"
    all_credentialed = ["openai", "anthropic", "google"]

    resolved = resolve_providers(
        scenario_model_refs=scenario_model_refs,
        flag_provider=flag_provider,
        credentialed_providers=all_credentialed,
    )

    assert resolved == scenario_model_refs, (
        f"FR-18a per-scenario step must win; expected {scenario_model_refs!r}, got {resolved!r}"
    )
    assert flag_provider not in resolved or len(resolved) == 1, (
        "The --provider flag must be ignored when FR-18a step is present"
    )


# ---------------------------------------------------------------------------
# TC-011: FR-18b flag wins over FR-15 floor when no FR-18a step present
# ---------------------------------------------------------------------------


def test_tc011_flag_wins_over_floor_when_no_scenario_step():
    """TC-011 — no FR-18a step on scenario + --provider anthropic flag → resolved = anthropic only."""
    from qai.resolution import resolve_providers  # type: ignore[import]

    resolved = resolve_providers(
        scenario_model_refs=[],       # no FR-18a step
        flag_provider="anthropic",
        credentialed_providers=["openai", "anthropic", "google"],
    )

    assert resolved == ["anthropic"], (
        f"FR-18b flag must narrow to anthropic only; got {resolved!r}"
    )


# ---------------------------------------------------------------------------
# TC-012: FR-15 floor used when neither FR-18a nor FR-18b applies
# ---------------------------------------------------------------------------


def test_tc012_floor_used_when_no_step_no_flag():
    """TC-012 — no FR-18a step, no flag → resolved set = all credentialed providers."""
    from qai.resolution import resolve_providers  # type: ignore[import]

    credentialed = ["openai", "anthropic"]

    resolved = resolve_providers(
        scenario_model_refs=[],    # no FR-18a step
        flag_provider=None,        # no --provider flag
        credentialed_providers=credentialed,
    )

    assert set(resolved) == set(credentialed), (
        f"FR-15 floor must equal credentialed providers; expected {credentialed!r}, got {resolved!r}"
    )


# ---------------------------------------------------------------------------
# TC-013: credential-shaped value rejected as provider argument → ValueError
# ---------------------------------------------------------------------------


def test_tc013_credential_string_rejected_as_provider_name(fake_key):
    """TC-013 — resolution function called with a key-shaped string as the provider name
    must raise ValueError (or a named validation error); must not use the key as a provider name."""
    from qai.resolution import resolve_providers  # type: ignore[import]

    with pytest.raises((ValueError, Exception)) as exc_info:
        resolve_providers(
            scenario_model_refs=[],
            flag_provider=fake_key,   # a key-shaped value passed as provider name
            credentialed_providers=["openai", "anthropic"],
        )

    # The error must NOT have silently accepted the key as a provider name
    error_str = str(exc_info.value)
    # Ensure it is a validation error, not just any random error
    assert exc_info.type in (ValueError, TypeError) or "invalid" in error_str.lower() or "provider" in error_str.lower(), (
        f"Expected a validation error rejecting the credential-shaped string; got {exc_info.type.__name__}: {error_str}"
    )
