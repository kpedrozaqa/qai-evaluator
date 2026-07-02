"""
Unit tests for provider/model precedence resolution (FR-18a > FR-18b > FR-15).

TCs covered:
  TC-010  FR-18 — per-scenario step (FR-18a) wins over --provider flag (FR-18b)
  TC-011  FR-18 — --provider flag (FR-18b) wins over floor (FR-15) when no FR-18a step
  TC-012  FR-18/FR-15 — floor used when neither FR-18a nor FR-18b applies
  TC-013  FR-19 — credential-shaped string rejected as provider name → ValueError
  TC-014  FR-15 bare provider name (no model) → engine.run_scenarios raises ValueError
           with actionable message before any adapter is called
  TC-015  FR-18a — two add_model_ref calls produce model_refs with both refs;
           resolve_providers with two scenario_model_refs returns both, flag and
           credentialed are ignored
  TC-016  FR-18a — three model refs in scenario_model_refs → all three in resolved
           list, in order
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


# ---------------------------------------------------------------------------
# TC-014: FR-15 floor bare provider name → engine raises ValueError
# ---------------------------------------------------------------------------


def test_tc014_bare_provider_name_raises_before_adapter_call():
    """TC-014 — when FR-15 floor fires (no targeting step, no --provider flag),
    run_scenarios must raise ValueError with an actionable message before any
    adapter is constructed or called."""
    import asyncio
    from unittest.mock import MagicMock

    from qai.engine import run_scenarios  # type: ignore[import]
    from qai.feature_parser import ParsedScenario  # type: ignore[import]
    from qai.plan_builder import EvaluationPlan, PromptSource  # type: ignore[import]

    plan = EvaluationPlan(
        scenario="Bare provider test",
        feature_file="bare.feature",
        prompt_source=PromptSource.INLINE,
        inline_prompt="Say hello.",
        model_refs=[],  # no targeting step → FR-15 floor fires
    )
    scenario = ParsedScenario(plan=plan, assertions=[])

    creds = MagicMock()
    creds.providers = {"anthropic": "placeholder-key-notreal"}

    adapter_spy = MagicMock()

    with pytest.raises(ValueError) as exc_info:
        asyncio.run(
            run_scenarios(
                scenarios=[scenario],
                credentials=creds,
                flag_provider=None,  # no flag → FR-15 floor
                adapter_factory=lambda provider, c: adapter_spy,
            )
        )

    msg = str(exc_info.value).lower()
    assert "model" in msg or "provider:model" in msg, (
        f"Error must mention 'model' or 'provider:model' to be actionable; got: {exc_info.value}"
    )
    adapter_spy.call.assert_not_called()


# ---------------------------------------------------------------------------
# TC-015: two add_model_ref calls → both refs in model_refs; resolve returns both
# ---------------------------------------------------------------------------


def test_tc015_two_model_refs_both_in_plan_and_resolved():
    """TC-015 — FR-18a: PlanBuilder.add_model_ref called twice yields model_refs
    containing both refs in insertion order. resolve_providers with those two
    scenario_model_refs returns both refs unchanged; the --provider flag and
    credentialed_providers list are both ignored (FR-18a wins unconditionally)."""
    from qai.plan_builder import EvaluationPlan, PlanBuilder, PromptSource  # type: ignore[import]
    from qai.resolution import resolve_providers  # type: ignore[import]

    builder = PlanBuilder(scenario="Multi-model TC-015", feature_file="tc015.feature")
    builder.add_model_ref("anthropic:m1")
    builder.add_model_ref("openai:m2")
    builder.set_inline_prompt("Hello.")
    plan = builder.build()

    # Both refs must appear in plan.model_refs in insertion order.
    assert plan.model_refs == ["anthropic:m1", "openai:m2"], (
        f"EvaluationPlan.model_refs must contain both refs in insertion order; "
        f"got {plan.model_refs!r}"
    )

    # resolve_providers must return both, ignoring flag and credentialed list.
    resolved = resolve_providers(
        scenario_model_refs=plan.model_refs,
        flag_provider="google",          # must be ignored under FR-18a
        credentialed_providers=["google"],  # must be ignored under FR-18a
    )

    assert resolved == ["anthropic:m1", "openai:m2"], (
        f"FR-18a: resolve_providers must return both scenario model refs in order "
        f"and ignore --provider flag and credentialed list; got {resolved!r}"
    )
    assert "google" not in resolved, (
        "The --provider flag value ('google') must NOT appear in resolved refs when FR-18a applies"
    )


# ---------------------------------------------------------------------------
# TC-016: three model refs in FR-18a step → all three in resolved list, in order
# ---------------------------------------------------------------------------


def test_tc016_three_model_refs_all_resolved_in_order():
    """TC-016 — FR-18a: three add_model_ref calls produce three refs in model_refs
    and resolve_providers returns all three in insertion order. The flag and
    credentialed list are still ignored."""
    from qai.plan_builder import PlanBuilder  # type: ignore[import]
    from qai.resolution import resolve_providers  # type: ignore[import]

    builder = PlanBuilder(scenario="Three-model TC-016", feature_file="tc016.feature")
    builder.add_model_ref("anthropic:claude-a")
    builder.add_model_ref("openai:gpt-a")
    builder.add_model_ref("google:gemini-a")
    builder.set_inline_prompt("Tell me something.")
    plan = builder.build()

    assert plan.model_refs == ["anthropic:claude-a", "openai:gpt-a", "google:gemini-a"], (
        f"EvaluationPlan.model_refs must contain all three refs in insertion order; "
        f"got {plan.model_refs!r}"
    )

    resolved = resolve_providers(
        scenario_model_refs=plan.model_refs,
        flag_provider="openai",          # must be ignored
        credentialed_providers=["openai"],  # must be ignored
    )

    assert resolved == ["anthropic:claude-a", "openai:gpt-a", "google:gemini-a"], (
        f"FR-18a: all three scenario model refs must be resolved in insertion order; "
        f"got {resolved!r}"
    )
    assert len(resolved) == 3, (
        f"Exactly three refs must be returned; got {len(resolved)}: {resolved!r}"
    )
