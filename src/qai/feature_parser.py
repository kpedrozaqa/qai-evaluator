"""qai.feature_parser — discover + parse + validate .feature files (plan.md §3.6).

We drive behave's Gherkin parser *in-process* (plan.md §3.1/§3.6) — the end user
never runs `behave` directly. This module turns each `.feature` file into a list
of validated `ParsedScenario` records (an `EvaluationPlan` plus its assertions),
and reports authoring/parse errors deterministically at `list`/validation time,
before any model call (plan.md §3.6 item 2).

Two failure classes are distinguished, both named with the offending file:
  - `FeatureParseError` — the file is not valid Gherkin, or a scenario body has
    lines behave could not attach as steps (silent-drop guard, TC-041).
  - `AuthoringError` (from plan_builder) — the Gherkin is well-formed but the
    prompt-source invariant is violated (zero or both modes) (FR-04b, TC-042/043).

Step matching is whole-line anchored (plan.md §3.6 item 1): the three vocabularies
(prompt-source, targeting, assertion) are lexically distinct, so no authored line
can satisfy two of them.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

from behave.parser import ParserError, parse_feature

from qai.evaluator import Assertion
from qai.plan_builder import AuthoringError, EvaluationPlan, PlanBuilder


class FeatureParseError(Exception):
    """Raised when a .feature file is not valid Gherkin (FR-05, TC-041).

    The message names the file so the author can locate it without a model call.
    """


# --------------------------------------------------------------------------- #
# Step vocabulary (whole-line anchored; plan.md §3.6). Wording is the BA+QA
# ratified phrasing carried by the fixtures; each vocabulary is lexically
# distinct so no line can match two categories.
# --------------------------------------------------------------------------- #

_RE_PROMPT_INLINE = re.compile(r"^the prompt is:?$")
_RE_PROMPT_TEMPLATE = re.compile(r'^the prompt template is "(?P<path>[^"]*)"$')
_RE_TEMPLATE_VAR = re.compile(
    r'^the template variable "(?P<name>[^"]*)" is "(?P<value>[^"]*)"$'
)
_RE_MODEL_TARGET = re.compile(r'^the model under test is "(?P<ref>[^"]*)"$')
_RE_RUN = re.compile(r"^I run the evaluation$")

_RE_ASSERT_CONTAINS = re.compile(r'^the response should contain "(?P<expected>.*)"$')
_RE_ASSERT_REGEX = re.compile(
    r'^the response should match the pattern "(?P<expected>.*)"$'
)
_RE_ASSERT_SCHEMA = re.compile(
    r'^the response should match the JSON schema "(?P<expected>[^"]*)"$'
)
_RE_ASSERT_TOOL_CALL = re.compile(
    r'^the tool "(?P<name>[^"]*)" should have been called$'
)
_RE_ASSERT_TOOL_NONE = re.compile(r"^no tool should have been called$")


@dataclass
class ParsedScenario:
    """A validated scenario: its run plan plus the assertions to evaluate."""

    plan: EvaluationPlan
    assertions: list[Assertion] = field(default_factory=list)


def _accounted_line_numbers(scenario) -> set[int]:
    """Line numbers behave attached as steps (plus the scenario header).

    Used to detect a silently-dropped body line (a line behave could not parse
    as a step) — the structural malformed-Gherkin signal (TC-041).
    """
    lines = {scenario.line}
    for step in scenario.steps:
        lines.add(step.line)
    return lines


def _assert_no_dropped_lines(*, raw_text: str, scenario, feature_file: str) -> None:
    """Flag a scenario body line behave dropped (not a step / docstring / table).

    behave silently ignores lines under a Scenario that are not valid steps
    (e.g. a line missing its Given/When/Then keyword). Those lines never appear
    in `scenario.steps`, so a scenario with dropped content is malformed Gherkin
    that must be surfaced, not skipped (FR-05, TC-041).
    """
    step_lines = sorted(s.line for s in scenario.steps)
    source_lines = raw_text.splitlines()

    # Determine this scenario's line span: from its header to the last step's
    # docstring/table (or the next scenario / EOF).
    start = scenario.line  # 1-based
    end = len(source_lines)

    in_docstring = False
    accounted = _accounted_line_numbers(scenario)

    for lineno in range(start + 1, end + 1):
        raw = source_lines[lineno - 1]
        stripped = raw.strip()

        # Stop at the next Scenario / Feature / Rule / Background header.
        low = stripped.lower()
        if lineno != start and (
            low.startswith("scenario:")
            or low.startswith("scenario outline:")
            or low.startswith("feature:")
            or low.startswith("rule:")
            or low.startswith("background:")
            or low.startswith("@")
        ):
            break

        if not stripped or stripped.startswith("#"):
            continue

        # Toggle docstring fences; content inside a docstring is step text.
        if stripped.startswith('"""') or stripped.startswith("```"):
            in_docstring = not in_docstring
            continue
        if in_docstring:
            continue

        # Table rows and step lines are accounted for.
        if stripped.startswith("|"):
            continue
        if lineno in accounted:
            continue

        # A non-step, non-docstring, non-table content line under a scenario is
        # a dropped/malformed line.
        raise FeatureParseError(
            f"parse error in '{feature_file}': scenario "
            f"'{scenario.name}' has an invalid Gherkin line at line {lineno}: "
            f"{stripped!r} (expected a Given/When/Then step)"
        )


def _build_scenario(*, scenario, feature_file: str) -> ParsedScenario:
    """Translate one behave scenario into a ParsedScenario (plan + assertions)."""
    builder = PlanBuilder(scenario=scenario.name, feature_file=feature_file)
    assertions: list[Assertion] = []

    for step in scenario.steps:
        name = step.name

        m = _RE_PROMPT_INLINE.match(name)
        if m:
            builder.set_inline_prompt(step.text or "")
            continue

        m = _RE_PROMPT_TEMPLATE.match(name)
        if m:
            builder.set_template_prompt(m.group("path"))
            continue

        m = _RE_TEMPLATE_VAR.match(name)
        if m:
            builder.add_template_variable(m.group("name"), m.group("value"))
            continue

        m = _RE_MODEL_TARGET.match(name)
        if m:
            builder.add_model_ref(m.group("ref"))
            continue

        if _RE_RUN.match(name):
            continue

        m = _RE_ASSERT_CONTAINS.match(name)
        if m:
            assertions.append(Assertion(category="text_contains", expected=m.group("expected")))
            continue

        m = _RE_ASSERT_REGEX.match(name)
        if m:
            assertions.append(Assertion(category="regex", expected=m.group("expected")))
            continue

        m = _RE_ASSERT_SCHEMA.match(name)
        if m:
            assertions.append(Assertion(category="json_schema", expected=m.group("expected")))
            continue

        m = _RE_ASSERT_TOOL_CALL.match(name)
        if m:
            assertions.append(Assertion(category="tool_call", expected=m.group("name")))
            continue

        if _RE_ASSERT_TOOL_NONE.match(name):
            assertions.append(Assertion(category="tool_call_none", expected=None))
            continue

        # An unrecognized (but syntactically valid) step is an authoring problem,
        # not a crash — surface it named. This keeps the vocabulary closed.
        raise FeatureParseError(
            f"parse error in '{feature_file}': scenario '{scenario.name}' has "
            f"an unrecognized step: {name!r}"
        )

    # PlanBuilder.build() enforces the exactly-one-prompt-source invariant and
    # raises AuthoringError naming scenario + file on violation (FR-04b).
    plan = builder.build()
    return ParsedScenario(plan=plan, assertions=assertions)


def parse_feature_file(path: Path | str) -> list[ParsedScenario]:
    """Parse and validate a single .feature file into ParsedScenario records.

    Raises FeatureParseError (malformed Gherkin, named file) or AuthoringError
    (prompt-source invariant, named scenario+file). Never makes a model call.
    """
    path = Path(path)
    feature_file = path.name
    raw_text = path.read_text(encoding="utf-8")

    try:
        feature = parse_feature(raw_text)
    except ParserError as exc:
        raise FeatureParseError(
            f"parse error in '{feature_file}': {exc}"
        ) from exc

    if feature is None:
        raise FeatureParseError(
            f"parse error in '{feature_file}': file contains no parseable feature"
        )

    scenarios: list[ParsedScenario] = []
    for scenario in feature.scenarios:
        _assert_no_dropped_lines(
            raw_text=raw_text, scenario=scenario, feature_file=feature_file
        )
        scenarios.append(_build_scenario(scenario=scenario, feature_file=feature_file))
    return scenarios


def discover_feature_files(path: Path | str) -> list[Path]:
    """Return the sorted .feature files under a directory (or the file itself)."""
    path = Path(path)
    if path.is_file():
        return [path]
    return sorted(path.rglob("*.feature"))


def discover_scenarios(path: Path | str) -> list[ParsedScenario]:
    """Discover, parse, and validate every scenario under a path.

    Raises on the first malformed/invalid file so a bad file is never silently
    skipped (FR-05). The caller (CLI) turns the exception into a named error and
    a non-zero exit.
    """
    scenarios: list[ParsedScenario] = []
    for feature_file in discover_feature_files(path):
        scenarios.extend(parse_feature_file(feature_file))
    return scenarios
