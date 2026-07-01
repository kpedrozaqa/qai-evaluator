"""qai.reporters — three pure ResultSet → sink renderers (plan.md §3.8).

No network, no credential access. The ResultSet handed in is already redacted at
the engine boundary (plan.md §3.1), so nothing here can leak a key.

Security controls built in here:
  - HTML: Jinja2 autoescape ON, no `| safe` on any dynamic value (F-03), a
    restrictive CSP <meta> tag (F-03 hardening ASK), fully self-contained — all
    CSS inlined, zero external <link>/<script src>/network references (F-08).
  - Semantic HTML: <table> with <th scope>, heading hierarchy, text outcome
    labels (never color-only) (ux §5 / TC-NFR-06).
  - File writes use a least-permissive mode (F-06) and surface an unwritable path
    as a named ReportWriteError rather than a silent fallback (ux §3 C6/C7).
"""

from __future__ import annotations

import json
import os
import stat
from pathlib import Path

from jinja2 import Environment, select_autoescape
from rich.console import Console
from rich.table import Table

from qai.models import ToolCapture


class ReportWriteError(Exception):
    """Raised when a report file cannot be written (ux §3 C6/C7)."""


def _outcome_label(value) -> str:
    """Normalize an outcome (enum or str) to its text label."""
    return getattr(value, "value", None) or str(value)


def _capture_label(value) -> str:
    return getattr(value, "value", None) or str(value)


def _tool_call_names(cell) -> list[str]:
    return [getattr(tc, "name", str(tc)) for tc in getattr(cell, "tool_calls", []) or []]


# --------------------------------------------------------------------------- #
# Terminal reporter (rich).
# --------------------------------------------------------------------------- #


def render_terminal(result_set) -> str:
    """Render the terminal report to a string (TC-026/027/028).

    Outcome labels are rendered as literal text so the report is fully legible
    with color stripped (NFR-Reporting-01, ux §5). rich honors NO_COLOR / non-TTY.
    """
    console = Console(record=True, force_terminal=False)

    console.print("qai evaluation report")
    console.print("")

    detail = Table(title="Results")
    detail.add_column("Scenario")
    detail.add_column("Model")
    detail.add_column("Outcome")
    detail.add_column("Tools")

    for cell in result_set.cells:
        outcome = _outcome_label(cell.outcome)
        capture = _capture_label(getattr(cell, "tool_capture", ""))
        names = _tool_call_names(cell)
        if capture == ToolCapture.RECORDED.value and names:
            tools_text = ", ".join(names)
        elif capture == ToolCapture.NONE_INVOKED.value:
            tools_text = "no tools invoked"
        elif capture == ToolCapture.NOT_APPLICABLE.value:
            tools_text = "n/a"
        else:
            tools_text = "no tools invoked" if not names else ", ".join(names)
        detail.add_row(str(cell.scenario), str(cell.model_ref), outcome, tools_text)

    console.print(detail)

    summary = result_set.summary
    console.print("")
    console.print("Summary")
    console.print(
        f"PASS {summary.pass_count}  "
        f"FAIL {summary.fail_count}  "
        f"ERROR {summary.error_count}  "
        f"SKIPPED {summary.skipped_count}"
    )

    return console.export_text()


# --------------------------------------------------------------------------- #
# JSON reporter (stdlib json — a real serializer, F-03 point 5).
# --------------------------------------------------------------------------- #


def _cell_to_dict(cell) -> dict:
    return {
        "scenario": str(cell.scenario),
        "model_ref": str(cell.model_ref),
        "outcome": _outcome_label(cell.outcome),
        "tool_capture": _capture_label(getattr(cell, "tool_capture", "")),
        "tool_calls": [
            {
                "name": getattr(tc, "name", ""),
                "args_available": getattr(tc, "args_available", False),
                "result_available": getattr(tc, "result_available", False),
            }
            for tc in getattr(cell, "tool_calls", []) or []
        ],
    }


def _result_set_to_dict(result_set) -> dict:
    summary = result_set.summary
    return {
        "cells": [_cell_to_dict(c) for c in result_set.cells],
        "summary": {
            "pass_count": summary.pass_count,
            "fail_count": summary.fail_count,
            "error_count": summary.error_count,
            "skipped_count": summary.skipped_count,
        },
    }


def render_json(result_set) -> str:
    """Render the ResultSet as a JSON string (TC-029)."""
    return json.dumps(_result_set_to_dict(result_set), indent=2, ensure_ascii=False)


# --------------------------------------------------------------------------- #
# HTML reporter (Jinja2, autoescape ON — F-03).
# --------------------------------------------------------------------------- #

# Self-contained template: all CSS inline, no external assets, no JS required for
# content, restrictive CSP. `{{ }}` values are autoescaped by construction; no
# `| safe` filter appears anywhere below — untrusted model/tool text is inert.
_HTML_TEMPLATE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; img-src data:">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>qai evaluation report</title>
<style>
body { font-family: system-ui, sans-serif; margin: 2rem; color: #1a1a1a; background: #fff; }
h1, h2 { color: #111; }
table { border-collapse: collapse; width: 100%; margin-bottom: 1.5rem; }
th, td { border: 1px solid #999; padding: 0.4rem 0.6rem; text-align: left; vertical-align: top; }
th { background: #f0f0f0; }
.outcome-PASS { font-weight: bold; }
.outcome-FAIL { font-weight: bold; }
.outcome-ERROR { font-weight: bold; }
.outcome-SKIPPED { font-weight: bold; }
.tools { font-family: monospace; font-size: 0.9em; }
</style>
</head>
<body>
<h1>qai evaluation report</h1>

<h2>Summary</h2>
<table>
<thead>
<tr>
<th scope="col">PASS</th>
<th scope="col">FAIL</th>
<th scope="col">ERROR</th>
<th scope="col">SKIPPED</th>
</tr>
</thead>
<tbody>
<tr>
<td>{{ summary.pass_count }}</td>
<td>{{ summary.fail_count }}</td>
<td>{{ summary.error_count }}</td>
<td>{{ summary.skipped_count }}</td>
</tr>
</tbody>
</table>

<h2>Results</h2>
<table>
<thead>
<tr>
<th scope="col">Scenario</th>
<th scope="col">Model</th>
<th scope="col">Outcome</th>
<th scope="col">Tool capture</th>
<th scope="col">Tools</th>
<th scope="col">Response</th>
</tr>
</thead>
<tbody>
{% for cell in cells %}
<tr>
<th scope="row">{{ cell.scenario }}</th>
<td>{{ cell.model_ref }}</td>
<td class="outcome-{{ cell.outcome }}">{{ cell.outcome }}</td>
<td>{{ cell.tool_capture }}</td>
<td class="tools">{% if cell.tool_names %}{{ cell.tool_names | join(", ") }}{% elif cell.tool_capture == "NONE_INVOKED" %}no tools invoked{% else %}n/a{% endif %}</td>
<td>{{ cell.response_text }}</td>
</tr>
{% endfor %}
</tbody>
</table>
</body>
</html>
"""


def _html_cell_context(cell) -> dict:
    return {
        "scenario": str(cell.scenario),
        "model_ref": str(cell.model_ref),
        "outcome": _outcome_label(cell.outcome),
        "tool_capture": _capture_label(getattr(cell, "tool_capture", "")),
        "tool_names": _tool_call_names(cell),
        "response_text": str(getattr(cell, "response_text", "") or ""),
    }


def render_html(result_set) -> str:
    """Render the ResultSet as a self-contained HTML string (TC-030/053).

    Autoescaping is ON: model/tool text is rendered as escaped entities, never
    live markup (F-03). The output references no external asset (F-08).
    """
    env = Environment(autoescape=select_autoescape(default=True, default_for_string=True))
    template = env.from_string(_HTML_TEMPLATE)
    summary = result_set.summary
    return template.render(
        cells=[_html_cell_context(c) for c in result_set.cells],
        summary={
            "pass_count": summary.pass_count,
            "fail_count": summary.fail_count,
            "error_count": summary.error_count,
            "skipped_count": summary.skipped_count,
        },
    )


# --------------------------------------------------------------------------- #
# File writers (least-permissive mode F-06; named error on failure C6/C7).
# --------------------------------------------------------------------------- #


def _write_report(content: str, path: Path) -> None:
    """Write report text to `path` with owner-only permissions (F-06).

    Any OS write failure is re-raised as a named ReportWriteError so the CLI can
    surface it distinctly and exit non-zero — never a silent terminal-only
    fallback (ux §3 C6/C7).
    """
    path = Path(path)
    try:
        path.write_text(content, encoding="utf-8")
        try:
            os.chmod(path, stat.S_IRUSR | stat.S_IWUSR)
        except OSError:
            # Permission tightening is best-effort on platforms without POSIX
            # modes; the write itself succeeded.
            pass
    except OSError as exc:
        raise ReportWriteError(
            f"could not write report to {path}: {type(exc).__name__}"
        ) from exc


def write_json_report(result_set, path: Path | str) -> None:
    """Write the JSON report to a file (TC-051/051b)."""
    _write_report(render_json(result_set), Path(path))


def write_html_report(result_set, path: Path | str) -> None:
    """Write the HTML report to a file (TC-053/054)."""
    _write_report(render_html(result_set), Path(path))
