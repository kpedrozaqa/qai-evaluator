"""qai.models — in-memory domain model (plan.md §3.3).

No persistence. Everything here is an ephemeral, typed record produced during a
single run and discarded on exit. The security-critical invariant (plan.md §3.1,
security-review F-02): a credential MUST NEVER enter a ResultCell or ErrorInfo.
`build_error_cell` is the redaction choke-point that enforces it — provider
exceptions are reduced to a safe, redacted message built from their type only,
never from the raw exception text (which SDKs may populate with the API key).
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from enum import Enum
from typing import Any


class Outcome(Enum):
    """Result outcome taxonomy (plan.md §3.3).

    FAIL = ran, assertion unmet. ERROR/SKIPPED = did not run. These are kept
    structurally distinct so reporters can never conflate them (FR-14).
    """

    PASS = "PASS"
    FAIL = "FAIL"
    ERROR = "ERROR"
    SKIPPED = "SKIPPED"


class ToolCapture(Enum):
    """Whether MCP tool-call capture applied to a cell (FR-11).

    RECORDED       — one or more tool calls were observed and recorded.
    NONE_INVOKED   — the model ran but explicitly invoked zero tools.
    NOT_APPLICABLE — the call errored before the tool phase; capture never ran.
    """

    RECORDED = "RECORDED"
    NONE_INVOKED = "NONE_INVOKED"
    NOT_APPLICABLE = "NOT_APPLICABLE"


class SkipReason(Enum):
    """Reason a cell was SKIPPED rather than run (FR-03/FR-16)."""

    MISSING_CREDENTIALS = "MISSING_CREDENTIALS"


@dataclass
class ToolCall:
    """A single MCP tool call observed during a model call (FR-10/11/12).

    `name` is the guaranteed floor (always available). Arguments and result are
    a SHOULD, captured opportunistically; the `*_available` flags let the report
    distinguish "no args" from "args not captured" without ambiguity.
    """

    name: str
    arguments: dict | None = None
    result: Any | None = None
    args_available: bool = False
    result_available: bool = False


@dataclass
class AssertionResult:
    """The outcome of evaluating one assertion, carrying its category so the
    report can show *which* assertion type failed (Story 4 AC6)."""

    category: str
    outcome: Outcome
    detail: str = ""


@dataclass
class ErrorInfo:
    """A redacted description of a cell error. Never carries raw SDK text."""

    kind: str
    message: str


@dataclass
class TokenUsage:
    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0


@dataclass
class ResultCell:
    """One (scenario × model) result. Reporters only ever see these — never a
    credential (plan.md §3.1). Every string field here is redaction-safe."""

    scenario: str
    model_ref: str
    outcome: Outcome
    response_text: str = ""
    tokens: TokenUsage | None = None
    assertion_results: list[AssertionResult] = field(default_factory=list)
    tool_calls: list[ToolCall] = field(default_factory=list)
    tool_capture: ToolCapture = ToolCapture.NOT_APPLICABLE
    error: ErrorInfo | None = None
    skip_reason: SkipReason | None = None


@dataclass
class Summary:
    """Totals by outcome (FR-13)."""

    pass_count: int = 0
    fail_count: int = 0
    error_count: int = 0
    skipped_count: int = 0


@dataclass
class ResultSet:
    """All cells for a run plus the computed summary. Already redacted by the
    time a reporter receives it (plan.md §3.1)."""

    cells: list[ResultCell] = field(default_factory=list)
    summary: Summary = field(default_factory=Summary)


@dataclass(frozen=True)
class Credentials:
    """Immutable provider→key map loaded once from .env (plan.md §3.2).

    Injected into adapters; never serialized, never entered into a ResultCell,
    never logged. Lives only in the adapter layer.
    """

    providers: dict[str, str] = field(default_factory=dict)


# --------------------------------------------------------------------------- #
# Redaction choke-point (security-review F-02).
# --------------------------------------------------------------------------- #

# Patterns for credential-shaped fragments that might appear in a raw SDK
# exception string. We do NOT rely on this to scrub-then-forward: the primary
# defense is to never use the raw exception text at all (build_error_cell below
# constructs the message from the exception *type* only). This scrubber is a
# belt-and-suspenders second layer applied to any text that does get surfaced.
_SECRET_FRAGMENT_PATTERNS = [
    re.compile(r"sk-[A-Za-z0-9_\-]{8,}"),
    re.compile(r"Bearer\s+\S+", re.IGNORECASE),
    re.compile(r"Authorization[:=]\s*\S+", re.IGNORECASE),
    re.compile(r"AIza[A-Za-z0-9_\-]{10,}"),
    re.compile(r"(?i)(api[_\-]?key|token|secret)\s*[:=]\s*\S+"),
]

_REDACTED = "[REDACTED]"


def redact(text: str) -> str:
    """Scrub credential-shaped fragments from an arbitrary string."""
    if not text:
        return text
    for pattern in _SECRET_FRAGMENT_PATTERNS:
        text = pattern.sub(_REDACTED, text)
    return text


def build_error_cell(
    *,
    scenario: str,
    model_ref: str,
    error: BaseException,
) -> ResultCell:
    """Construct an ERROR ResultCell from a provider exception WITHOUT leaking a
    credential (security-review F-02).

    The message is built from the exception's *type name* only — never its
    stringified value, which provider SDKs frequently populate with the API key
    or the Authorization header. A generic redaction pass is applied as a second
    layer. The result is guaranteed free of the raw exception text.
    """
    kind = type(error).__name__
    # Deliberately do NOT interpolate str(error) — that is the leak vector.
    message = f"{kind}: provider call failed (details withheld to avoid credential exposure)"
    return ResultCell(
        scenario=scenario,
        model_ref=model_ref,
        outcome=Outcome.ERROR,
        tool_capture=ToolCapture.NOT_APPLICABLE,
        error=ErrorInfo(kind=redact(kind), message=redact(message)),
    )
