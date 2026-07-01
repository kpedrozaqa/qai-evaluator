"""qai.engine — the run→report orchestration core (plan.md §3.1).

Stateless pipeline: discover+validate scenarios (feature_parser) → resolve the
provider set per scenario (resolution) → execute each (scenario × model) cell
against a mocked-or-real ProviderClient adapter → evaluate assertions
(evaluator) → aggregate into a redacted ResultSet (models).

Security-critical seams:
  - Credentials enter only via `load_credentials` and live only in the adapter
    layer; they never enter a ResultCell (plan.md §3.1). A provider exception is
    reduced to a redacted ERROR cell through `build_error_cell` — the F-02
    choke-point — so no SDK exception text (which may echo the key) reaches any
    output sink.
  - Failure isolation (NFR-Reliability-01): one cell's error never aborts its
    siblings; the run completes and errors are results, not crashes.

`load_credentials` and `create_adapter` are imported here so tests patch them at
this module's namespace (the adapter/MCP seam).
"""

from __future__ import annotations

from pathlib import Path

from qai.credentials import load_credentials  # noqa: F401 (patched seam)
from qai.evaluator import evaluate_assertion
from qai.feature_parser import ParsedScenario, discover_scenarios
from qai.models import (
    AssertionResult,
    Outcome,
    ResultCell,
    ResultSet,
    SkipReason,
    Summary,
    ToolCall,
    ToolCapture,
    build_error_cell,
)
from qai.resolution import resolve_providers


def create_adapter(provider: str, credentials):
    """Construct a ProviderClient adapter for a provider (plan.md §3.4a).

    This is the single adapter-construction seam; tests patch it to inject mocks
    so no real SDK/network is exercised. The real adapter set (OpenAI/Anthropic/
    Google) is added behind this function without changing the engine.
    """
    raise NotImplementedError(
        "no real provider adapter is wired in v1's tested surface; "
        "create_adapter is the patch seam for the mocked adapter boundary"
    )


def _provider_of(model_ref: str) -> str:
    """The provider portion of a `provider:model` reference."""
    return model_ref.split(":", 1)[0]


def _tool_calls_from_result(result) -> list[ToolCall]:
    """Normalize an adapter result's tool_calls into ToolCall records."""
    raw = getattr(result, "tool_calls", None) or []
    calls: list[ToolCall] = []
    for tc in raw:
        if isinstance(tc, ToolCall):
            calls.append(tc)
            continue
        name = getattr(tc, "name", None) or (tc.get("name") if isinstance(tc, dict) else str(tc))
        calls.append(ToolCall(name=str(name)))
    return calls


def _capture_for(tool_calls: list[ToolCall]) -> ToolCapture:
    return ToolCapture.RECORDED if tool_calls else ToolCapture.NONE_INVOKED


async def run_single_cell(
    *,
    plan,
    model_ref: str,
    credentials,
    adapter_factory=None,
) -> ResultCell:
    """Execute one (scenario × model) cell into a redacted ResultCell.

    - Missing credential for the provider ⇒ SKIPPED(MISSING_CREDENTIALS); the
      adapter is never constructed or called (FR-03/16, TC-049).
    - A provider exception ⇒ redacted ERROR cell via build_error_cell (F-02); it
      never propagates, so sibling cells still run (NFR-Reliability-01).
    - Otherwise assertions are evaluated; any FAIL makes the cell FAIL, else PASS.
    """
    factory = adapter_factory if adapter_factory is not None else create_adapter
    scenario = plan.scenario
    provider = _provider_of(model_ref)

    provider_map = getattr(credentials, "providers", {}) or {}
    if provider not in provider_map:
        return ResultCell(
            scenario=scenario,
            model_ref=model_ref,
            outcome=Outcome.SKIPPED,
            tool_capture=ToolCapture.NOT_APPLICABLE,
            skip_reason=SkipReason.MISSING_CREDENTIALS,
        )

    try:
        adapter = factory(provider, credentials)
        result = await adapter.call(model_ref=model_ref, plan=plan)
    except BaseException as exc:  # noqa: BLE001 — deliberate: isolate + redact
        # F-02 choke-point: the exception text is discarded; the cell carries a
        # redacted, type-only message so no credential byte can leak.
        return build_error_cell(scenario=scenario, model_ref=model_ref, error=exc)

    response_text = str(getattr(result, "text", "") or "")
    tool_calls = _tool_calls_from_result(result)
    capture = _capture_for(tool_calls)

    cell = ResultCell(
        scenario=scenario,
        model_ref=model_ref,
        outcome=Outcome.PASS,
        response_text=response_text,
        tool_calls=tool_calls,
        tool_capture=capture,
    )

    assertion_results: list[AssertionResult] = []
    for assertion in getattr(plan, "assertions", []) or []:
        assertion_results.append(evaluate_assertion(assertion=assertion, cell=cell))
    cell.assertion_results = assertion_results

    if any(r.outcome == Outcome.FAIL for r in assertion_results):
        cell.outcome = Outcome.FAIL

    return cell


def _summarize(cells: list[ResultCell]) -> Summary:
    summary = Summary()
    for cell in cells:
        if cell.outcome == Outcome.PASS:
            summary.pass_count += 1
        elif cell.outcome == Outcome.FAIL:
            summary.fail_count += 1
        elif cell.outcome == Outcome.ERROR:
            summary.error_count += 1
        elif cell.outcome == Outcome.SKIPPED:
            summary.skipped_count += 1
    return summary


def _cell_plan(parsed: ParsedScenario):
    """A per-cell plan object carrying the scenario, refs, and assertions."""
    # The EvaluationPlan already holds scenario/model_refs; attach assertions so
    # run_single_cell can evaluate them without a second lookup.
    plan = parsed.plan
    plan.assertions = parsed.assertions  # type: ignore[attr-defined]
    return plan


async def run_scenarios(
    *,
    scenarios: list[ParsedScenario],
    credentials,
    flag_provider: str | None = None,
    scenario_filter: str | None = None,
    adapter_factory=None,
    progress=None,
) -> ResultSet:
    """Run a set of parsed scenarios into a redacted ResultSet.

    Provider resolution per scenario (FR-18a > FR-18b > FR-15). Cells run
    sequentially; a cell error is isolated to that cell (NFR-Reliability-01).
    Progress (if given) is notified per cell so non-TTY liveness holds (§3.7).
    """
    credentialed = list((getattr(credentials, "providers", {}) or {}).keys())

    selected = scenarios
    if scenario_filter is not None:
        selected = [s for s in scenarios if s.plan.scenario == scenario_filter]

    # Pre-compute the flat list of (scenario, model_ref) cells for indexing.
    work: list[tuple[ParsedScenario, str]] = []
    for parsed in selected:
        model_refs = resolve_providers(
            scenario_model_refs=list(parsed.plan.model_refs),
            flag_provider=flag_provider,
            credentialed_providers=credentialed,
        )
        for ref in model_refs:
            work.append((parsed, ref))

    total = len(work)
    cells: list[ResultCell] = []
    for index, (parsed, ref) in enumerate(work, start=1):
        plan = _cell_plan(parsed)
        if progress is not None:
            progress.started(plan.scenario, ref, index, total)
        cell = await run_single_cell(
            plan=plan,
            model_ref=ref,
            credentials=credentials,
            adapter_factory=adapter_factory,
        )
        cells.append(cell)
        if progress is not None:
            progress.finished(plan.scenario, ref, cell.outcome.value, index, total)

    return ResultSet(cells=cells, summary=_summarize(cells))


async def run_all(
    *,
    path: Path | str,
    credentials,
    flag_provider: str | None = None,
    scenario_filter: str | None = None,
    adapter_factory=None,
    progress=None,
) -> ResultSet:
    """Discover scenarios under `path` and run them (plan.md §3.1)."""
    scenarios = discover_scenarios(path)
    return await run_scenarios(
        scenarios=scenarios,
        credentials=credentials,
        flag_provider=flag_provider,
        scenario_filter=scenario_filter,
        adapter_factory=adapter_factory,
        progress=progress,
    )
