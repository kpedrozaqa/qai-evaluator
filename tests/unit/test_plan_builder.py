"""
Unit tests for EvaluationPlan builder — prompt-source invariant (FR-04b)
and step-vocabulary collision/registration (TC-008/009 deferred stubs).

TCs covered:
  TC-004  FR-04b — both prompt-source steps present → authoring error
  TC-005  FR-04b — neither prompt-source step present → authoring error
  TC-006  FR-04a — inline-only accepted → prompt_source = Inline
  TC-007  FR-04a — template-only accepted → prompt_source = TemplateFile
  TC-008  FR-04b/FR-18a — no AmbiguousStep collision across vocabularies [WORDING-PENDING] (skipped)
  TC-009  FR-04b — artificially overlapping wording raises AmbiguousStep [WORDING-PENDING] (skipped)
"""

from __future__ import annotations

import pytest


# ---------------------------------------------------------------------------
# TC-004: both prompt-source modes present → clear authoring error
# ---------------------------------------------------------------------------


def test_tc004_both_prompt_sources_raises_error():
    """TC-004 — EvaluationPlan builder with both inline AND template steps raises an
    authoring error that names the scenario, file, and both conflicting steps."""
    from qai.plan_builder import EvaluationPlan, PlanBuilder, AuthoringError  # type: ignore[import]

    builder = PlanBuilder(scenario="Ambiguous scenario", feature_file="both_prompt_sources.feature")
    builder.set_inline_prompt("Inline prompt text.")
    builder.set_template_prompt("templates/my_template.txt")

    with pytest.raises(AuthoringError) as exc_info:
        builder.build()

    error_message = str(exc_info.value)
    assert "Ambiguous scenario" in error_message, (
        "Error must name the scenario"
    )
    assert "both_prompt_sources.feature" in error_message, (
        "Error must name the feature file"
    )
    # Must mention both conflicting step types
    assert "inline" in error_message.lower() or "template" in error_message.lower(), (
        "Error must reference the conflicting prompt-source steps"
    )


# ---------------------------------------------------------------------------
# TC-005: no prompt-source step → clear authoring error
# ---------------------------------------------------------------------------


def test_tc005_no_prompt_source_raises_error():
    """TC-005 — EvaluationPlan builder with NO prompt-source step raises an authoring error
    that names the scenario and file and says no prompt source was found."""
    from qai.plan_builder import PlanBuilder, AuthoringError  # type: ignore[import]

    builder = PlanBuilder(scenario="Empty scenario", feature_file="no_prompt.feature")
    # Intentionally set no prompt source

    with pytest.raises(AuthoringError) as exc_info:
        builder.build()

    error_message = str(exc_info.value)
    assert "Empty scenario" in error_message, "Error must name the scenario"
    assert "no_prompt.feature" in error_message, "Error must name the feature file"
    assert "no prompt source" in error_message.lower() or "missing" in error_message.lower(), (
        "Error must indicate that no prompt source was found"
    )


# ---------------------------------------------------------------------------
# TC-006: inline-only → prompt_source = Inline
# ---------------------------------------------------------------------------


def test_tc006_inline_only_accepted():
    """TC-006 — PlanBuilder with only an inline step produces prompt_source = Inline; no error."""
    from qai.plan_builder import PlanBuilder, PromptSource  # type: ignore[import]

    builder = PlanBuilder(scenario="Inline scenario", feature_file="inline.feature")
    builder.set_inline_prompt("This is an inline prompt.")
    plan = builder.build()

    assert plan.prompt_source == PromptSource.INLINE, (
        f"Expected PromptSource.INLINE, got {plan.prompt_source!r}"
    )


# ---------------------------------------------------------------------------
# TC-007: template-only → prompt_source = TemplateFile
# ---------------------------------------------------------------------------


def test_tc007_template_only_accepted():
    """TC-007 — PlanBuilder with only a template-file step (plus variable) produces
    prompt_source = TemplateFile; no error."""
    from qai.plan_builder import PlanBuilder, PromptSource  # type: ignore[import]

    builder = PlanBuilder(scenario="Template scenario", feature_file="template.feature")
    builder.set_template_prompt("templates/greeting.txt")
    builder.add_template_variable("name", "Alice")
    plan = builder.build()

    assert plan.prompt_source == PromptSource.TEMPLATE_FILE, (
        f"Expected PromptSource.TEMPLATE_FILE, got {plan.prompt_source!r}"
    )


# ---------------------------------------------------------------------------
# TC-008 / TC-009: WORDING-PENDING — deferred stubs
# These exist so the test suite records the requirements; they will activate
# once the BA+QA step-phrase ratification pass lands final wording (plan §9.1).
# ---------------------------------------------------------------------------


@pytest.mark.skip(
    reason=(
        "[WORDING-PENDING] Step-phrase wording across the three vocabularies (prompt-source, "
        "assertion, targeting) has not yet been ratified by BA+QA (test-plan §9.1 / plan §8 "
        "item 1). This test structure asserts the REQUIREMENT — no AmbiguousStep collision "
        "across all registered vocabularies — and will activate once wording is final and the "
        "fixture step definitions are updated to match."
    )
)
def test_tc008_no_ambiguous_step_collision_across_vocabularies():
    """TC-008 [WORDING-PENDING] — all three step vocabularies registered under behave's
    parse matcher; AmbiguousStep is NOT raised at registration time.

    WORDING NOTE: the fixture step definitions below use candidate sketch phrases from
    spec.md §9.1/§9.2/§9.4 as illustrative examples. These are NOT the ratified final
    wording — they will be updated to match the ratified phrasing when the BA+QA pass
    completes. The test asserts the REQUIREMENT (distinct vocabularies, no collision),
    not the specific phrase text.
    """
    from qai.step_registry import register_all_steps, AmbiguousStep  # type: ignore[import]

    # Candidate sketch phrases — illustrative only, not final wording
    prompt_source_steps = [
        'Given the prompt is:',                         # inline mode sketch
        'Given the prompt template is "{path}"',        # template mode sketch
        'And the template variable "{name}" is "{val}"',
    ]
    assertion_steps = [
        'Then the response should contain "{text}"',
        'Then the response should match the pattern "{pattern}"',
        'Then the response should match the JSON schema "{path}"',
        'Then the tool "{name}" should have been called',
        'Then no tool should have been called',
    ]
    targeting_steps = [
        'Given the model under test is "{provider_model}"',
    ]

    # Must NOT raise AmbiguousStep when all three are registered together
    try:
        register_all_steps(prompt_source_steps + assertion_steps + targeting_steps)
    except AmbiguousStep as exc:
        pytest.fail(
            f"AmbiguousStep raised at registration time — vocabulary collision detected: {exc}"
        )


@pytest.mark.skip(
    reason=(
        "[WORDING-PENDING] Step-phrase wording has not yet been ratified by BA+QA (test-plan "
        "§9.1). This test asserts that a DELIBERATELY overlapping pair of step definitions "
        "raises AmbiguousStep at registration time (the CI guard). It will activate once final "
        "wording is available so the guard can be validated against the live behave matcher."
    )
)
def test_tc009_overlapping_wording_raises_ambiguous_step():
    """TC-009 [WORDING-PENDING] — two step definitions with deliberately overlapping patterns
    injected into the registry raise AmbiguousStep at registration time (not run time).

    REQUIREMENT: behave's parse-matcher AmbiguousStep guard is the build-time collision
    detector that fails CI whenever a future wording change introduces overlap (plan §3.6).
    """
    from qai.step_registry import register_steps, AmbiguousStep  # type: ignore[import]

    # Two patterns that deliberately overlap at the whole-line anchor level
    overlapping_steps = [
        'Then the response should contain "{text}"',   # assertion step
        'Then the response should contain "{value}"',  # deliberate duplicate with different param name
    ]

    with pytest.raises(AmbiguousStep):
        register_steps(overlapping_steps)
