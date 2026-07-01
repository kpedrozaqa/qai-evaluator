"""qai.cli — the Typer CLI surface (plan.md §3.4).

Two commands, both thin orchestrators over the engine:

  qai list   — discover + validate scenarios (no model call); one row per
               scenario + file path; a malformed/invalid file is a named error
               and a non-zero exit, never a silent skip (FR-04/05, TC-040..044).
  qai run    — resolve providers, execute cells, render the terminal report to
               stdout (+ optional --json/--html files), progress to stderr.

Output discipline (plan.md §3.7): the report goes to stdout; progress and errors
go to stderr, so piping the report never interleaves progress noise. Credentials
never reach any sink here — the engine hands back an already-redacted ResultSet.
"""

from __future__ import annotations

import asyncio
import sys
from pathlib import Path

import typer

from qai import engine
from qai.feature_parser import (
    FeatureParseError,
    discover_feature_files,
    parse_feature_file,
)
from qai.plan_builder import AuthoringError
from qai.progress import create_progress_emitter
from qai.reporters import (
    ReportWriteError,
    render_terminal,
    write_html_report,
    write_json_report,
)

app = typer.Typer(
    add_completion=False,
    help="qai-evaluator — test prompts against LLM providers using Gherkin feature files.",
)


def _err(message: str) -> None:
    """Write an error line to stderr (never stdout — reports own stdout)."""
    print(message, file=sys.stderr)


@app.command("list")
def list_scenarios(
    path: Path = typer.Option(
        Path("."), "--path", help="Directory (or file) to discover .feature files in."
    ),
) -> None:
    """Discover and validate scenarios; print one row per scenario + file path."""
    try:
        feature_files = discover_feature_files(path)
    except OSError as exc:
        _err(f"error: could not read '{path}': {type(exc).__name__}")
        raise typer.Exit(code=1)

    rows: list[tuple[str, str]] = []
    for feature_file in feature_files:
        try:
            parsed = parse_feature_file(feature_file)
        except (FeatureParseError, AuthoringError) as exc:
            _err(f"error: {exc}")
            raise typer.Exit(code=1)
        for scenario in parsed:
            rows.append((scenario.plan.scenario, scenario.plan.feature_file))

    if not rows:
        _err("no scenarios found")
        raise typer.Exit(code=1)

    for name, feature_file in rows:
        typer.echo(f"{name}\t{feature_file}")


@app.command("run")
def run(
    path: Path = typer.Option(
        Path("."), "--path", help="Directory (or file) to discover .feature files in."
    ),
    scenario: str | None = typer.Option(
        None, "--scenario", help="Run only the scenario with this exact name (FR-06)."
    ),
    provider: str | None = typer.Option(
        None, "--provider", help="Narrow the run to this provider name (FR-18b)."
    ),
    json_path: Path | None = typer.Option(
        None, "--json", help="Also write the JSON report to this path (FR-14a)."
    ),
    html_path: Path | None = typer.Option(
        None, "--html", help="Also write the self-contained HTML report to this path (FR-14b)."
    ),
) -> None:
    """Run scenarios against the resolved provider set and render the report."""
    # Load credentials from the run path's .env (engine.load_credentials is the
    # single credential seam; tests patch it here).
    credentials = engine.load_credentials(Path(path) / ".env")
    provider_map = getattr(credentials, "providers", {}) or {}

    # FR-17 pre-flight: zero configured providers is a named error, not a run.
    if not provider_map:
        _err(
            "error: no providers configured — add at least one API key to your "
            ".env (no credentials found)"
        )
        raise typer.Exit(code=1)

    # Discover + validate before any model call (FR-04b/05).
    try:
        scenarios = engine.discover_scenarios(path)
    except (FeatureParseError, AuthoringError) as exc:
        _err(f"error: {exc}")
        raise typer.Exit(code=1)

    # FR-08: a --scenario filter with no match is a named error, nothing runs.
    if scenario is not None:
        matched = [s for s in scenarios if s.plan.scenario == scenario]
        if not matched:
            _err(f"error: no matching scenario named '{scenario}'")
            raise typer.Exit(code=1)

    emitter = create_progress_emitter()

    try:
        result_set = asyncio.run(
            engine.run_scenarios(
                scenarios=scenarios,
                credentials=credentials,
                flag_provider=provider,
                scenario_filter=scenario,
                progress=emitter,
            )
        )
    except ValueError as exc:
        # e.g. a credential-shaped targeting/provider value (FR-19).
        _err(f"error: {exc}")
        raise typer.Exit(code=1)

    # Report to stdout (progress went to stderr).
    typer.echo(render_terminal(result_set))

    if json_path is not None:
        try:
            write_json_report(result_set, json_path)
        except ReportWriteError as exc:
            _err(f"error: {exc}")
            raise typer.Exit(code=1)

    if html_path is not None:
        try:
            write_html_report(result_set, html_path)
        except ReportWriteError as exc:
            _err(f"error: {exc}")
            raise typer.Exit(code=1)


if __name__ == "__main__":
    app()
