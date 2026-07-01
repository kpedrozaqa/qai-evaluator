"""qai.progress — dual-mode progress emitter (plan.md §3.7).

Progress goes to stderr so it never interleaves with the report on stdout. Two
implementations are selected at startup:

  TTY mode     — a live status region (rich).
  Non-TTY mode — one append-only plain line per cell state transition, no ANSI,
                 so a CI log always shows liveness (ux §4).

Color is never the only signal — every transition carries a text label.
"""

from __future__ import annotations

import sys

from rich.console import Console


def is_terminal() -> bool:
    """Whether stderr is an interactive terminal. Patchable seam for tests."""
    return sys.stderr.isatty()


class ProgressEmitter:
    """Base interface: started/finished per (scenario × model) cell."""

    def started(self, scenario: str, model_ref: str, index: int, total: int) -> None:
        raise NotImplementedError

    def finished(
        self, scenario: str, model_ref: str, outcome: str, index: int, total: int
    ) -> None:
        raise NotImplementedError


class NonTTYProgressEmitter(ProgressEmitter):
    """Non-TTY: append-only plain stderr lines, no ANSI, no live region."""

    live = None

    def __init__(self, *, stream=None) -> None:
        self._stream = stream if stream is not None else sys.stderr

    def _write(self, line: str) -> None:
        self._stream.write(line + "\n")
        self._stream.flush()

    def started(self, scenario: str, model_ref: str, index: int, total: int) -> None:
        self._write(f"[{index}/{total}] {scenario} x {model_ref} -> start")

    def finished(
        self, scenario: str, model_ref: str, outcome: str, index: int, total: int
    ) -> None:
        self._write(f"[{index}/{total}] {scenario} x {model_ref} -> {outcome}")


class TTYProgressEmitter(ProgressEmitter):
    """TTY: status lines via a rich Console. Text label always accompanies color."""

    live = None

    def __init__(self, *, console: Console | None = None) -> None:
        self._console = console or Console(stderr=True)

    def started(self, scenario: str, model_ref: str, index: int, total: int) -> None:
        self._console.print(
            f"[{index}/{total}] {scenario} x {model_ref} -> running", style="cyan"
        )

    def finished(
        self, scenario: str, model_ref: str, outcome: str, index: int, total: int
    ) -> None:
        self._console.print(
            f"[{index}/{total}] {scenario} x {model_ref} -> {outcome}"
        )


def create_progress_emitter(*, console: Console | None = None) -> ProgressEmitter:
    """Select the emitter implementation from terminal detection (plan.md §3.7).

    A non-terminal stderr (piped / CI) selects the plain non-TTY emitter.
    """
    tty = console.is_terminal if console is not None else is_terminal()
    if tty:
        return TTYProgressEmitter(console=console)
    return NonTTYProgressEmitter()
