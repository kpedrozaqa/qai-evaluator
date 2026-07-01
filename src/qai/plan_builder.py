"""qai.plan_builder — EvaluationPlan builder + prompt-source invariant (FR-04b).

The two prompt-source modes (inline / template-file) are distinct, separately
tracked states. The build-time invariant asserts *exactly one* is set (plan.md
§3.6): zero or both is a deterministic authoring error naming scenario + file.
This validation runs at `list`/validation time, before any model call.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum


class PromptSource(Enum):
    """Which prompt-source mode a scenario uses (FR-04a). Exactly one per plan."""

    INLINE = "Inline"
    TEMPLATE_FILE = "TemplateFile"


class AuthoringError(Exception):
    """Raised when a scenario's authored steps are invalid (FR-04b).

    The message names the scenario and feature file so the author can locate and
    fix the problem without spending a model call.
    """


@dataclass
class EvaluationPlan:
    """A validated, ready-to-run plan for one scenario (plan.md §3.3)."""

    scenario: str
    feature_file: str
    prompt_source: PromptSource
    inline_prompt: str | None = None
    template_path: str | None = None
    template_variables: dict[str, str] = field(default_factory=dict)
    model_refs: list[str] = field(default_factory=list)


class PlanBuilder:
    """Accumulates a scenario's steps and validates the prompt-source invariant."""

    def __init__(self, *, scenario: str, feature_file: str) -> None:
        self.scenario = scenario
        self.feature_file = feature_file
        self._inline_prompt: str | None = None
        self._template_path: str | None = None
        self._template_variables: dict[str, str] = {}
        self._model_refs: list[str] = []

    def set_inline_prompt(self, text: str) -> None:
        self._inline_prompt = text

    def set_template_prompt(self, path: str) -> None:
        self._template_path = path

    def add_template_variable(self, name: str, value: str) -> None:
        self._template_variables[name] = value

    def add_model_ref(self, model_ref: str) -> None:
        self._model_refs.append(model_ref)

    def build(self) -> EvaluationPlan:
        has_inline = self._inline_prompt is not None
        has_template = self._template_path is not None

        if has_inline and has_template:
            raise AuthoringError(
                f"Ambiguous prompt source: scenario '{self.scenario}' in "
                f"'{self.feature_file}' has both an inline-prompt step and a "
                f"prompt-template step — choose exactly one."
            )
        if not has_inline and not has_template:
            raise AuthoringError(
                f"No prompt source: scenario '{self.scenario}' in "
                f"'{self.feature_file}' has neither an inline-prompt step nor a "
                f"prompt-template step — exactly one is required."
            )

        prompt_source = (
            PromptSource.INLINE if has_inline else PromptSource.TEMPLATE_FILE
        )
        return EvaluationPlan(
            scenario=self.scenario,
            feature_file=self.feature_file,
            prompt_source=prompt_source,
            inline_prompt=self._inline_prompt,
            template_path=self._template_path,
            template_variables=dict(self._template_variables),
            model_refs=list(self._model_refs),
        )
