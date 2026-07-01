"""
Integration tests for the MCP session wrapper — tool-call capture (FR-10/11/12).

TCs covered:
  TC-046  FR-10/11/12 — tool invoked: name/args/result captured with availability flags; RECORDED
  TC-047  FR-11       — zero tools invoked: NONE_INVOKED captured
  TC-048  FR-11       — call errors before tool phase: NOT_APPLICABLE (distinct from NONE_INVOKED)
"""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import pytest


# ---------------------------------------------------------------------------
# TC-046: tool invoked → RECORDED, name + args + result captured
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_tc046_mcp_tool_recorded():
    """TC-046 — MCP session wrapper with one call_tool invocation: ResultCell.tool_calls
    has one entry with name set, args_available=True, result_available=True,
    tool_capture = RECORDED."""
    from qai.mcp_wrapper import MCPSessionWrapper, run_cell_with_mcp  # type: ignore[import]
    from qai.models import ToolCapture  # type: ignore[import]

    # Build an in-process MCP session double
    session_double = AsyncMock()
    tool_result = MagicMock()
    tool_result.content = [MagicMock(text="search result text")]
    session_double.call_tool = AsyncMock(return_value=tool_result)

    # Wrap and invoke
    wrapper = MCPSessionWrapper(session=session_double)
    await wrapper.call_tool("search", {"query": "hello"})

    tool_calls = wrapper.recorded_calls

    assert len(tool_calls) == 1, f"Expected 1 recorded tool call, got {len(tool_calls)}"
    assert tool_calls[0].name == "search"
    assert tool_calls[0].args_available is True
    assert tool_calls[0].result_available is True
    assert wrapper.tool_capture == ToolCapture.RECORDED


# ---------------------------------------------------------------------------
# TC-047: zero tools invoked → NONE_INVOKED
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_tc047_mcp_no_tools_none_invoked():
    """TC-047 — MCP session wrapper where the model makes no tool calls:
    tool_calls empty; tool_capture = NONE_INVOKED."""
    from qai.mcp_wrapper import MCPSessionWrapper  # type: ignore[import]
    from qai.models import ToolCapture  # type: ignore[import]

    session_double = AsyncMock()
    wrapper = MCPSessionWrapper(session=session_double)
    # No call_tool invocations

    # Signal completion (model finished without calling any tools)
    wrapper.finalize_no_tools()

    assert wrapper.recorded_calls == [], f"Expected empty tool_calls, got {wrapper.recorded_calls!r}"
    assert wrapper.tool_capture == ToolCapture.NONE_INVOKED, (
        f"Expected NONE_INVOKED, got {wrapper.tool_capture!r}"
    )


# ---------------------------------------------------------------------------
# TC-048: call errors before tool phase → NOT_APPLICABLE (distinct from NONE_INVOKED)
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_tc048_mcp_error_before_tool_phase_not_applicable():
    """TC-048 — when the adapter raises an exception before the MCP tool phase,
    tool_capture = NOT_APPLICABLE, which must be distinct from NONE_INVOKED."""
    from qai.mcp_wrapper import MCPSessionWrapper  # type: ignore[import]
    from qai.models import ToolCapture  # type: ignore[import]

    session_double = AsyncMock()
    wrapper = MCPSessionWrapper(session=session_double)

    # Simulate error before any tool call
    wrapper.mark_not_applicable(reason="adapter error before tool phase")

    assert wrapper.tool_capture == ToolCapture.NOT_APPLICABLE, (
        f"Expected NOT_APPLICABLE after pre-tool-phase error; got {wrapper.tool_capture!r}"
    )
    assert wrapper.tool_capture != ToolCapture.NONE_INVOKED, (
        "NOT_APPLICABLE must differ from NONE_INVOKED (FR-11)"
    )
