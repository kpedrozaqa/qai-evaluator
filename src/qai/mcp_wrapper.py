"""qai.mcp_wrapper — MCP session observer + tool-call trace (FR-10/11/12).

Wraps an MCP ClientSession so every `call_tool` the model triggers is recorded
before the result is returned to the model loop. Tool name is always captured
(the guaranteed floor); arguments and result are captured opportunistically with
availability flags (plan.md §3.5).

The three-way ToolCapture distinction (FR-11):
  RECORDED       — at least one tool call was observed.
  NONE_INVOKED   — the model finished without invoking any tool.
  NOT_APPLICABLE — the call errored before the tool phase; capture never ran.
"""

from __future__ import annotations

from qai.models import ToolCall, ToolCapture


def _extract_result_text(result) -> tuple[object, bool]:
    """Best-effort extraction of a tool result's text content (FR-12 SHOULD)."""
    if result is None:
        return None, False
    content = getattr(result, "content", None)
    if content:
        parts = []
        for item in content:
            text = getattr(item, "text", None)
            if text is not None:
                parts.append(text)
        if parts:
            return "".join(parts), True
    return result, True


class MCPSessionWrapper:
    """Observes an MCP session, recording each tool call (FR-10/11/12)."""

    def __init__(self, *, session) -> None:
        self._session = session
        self.recorded_calls: list[ToolCall] = []
        self.tool_capture: ToolCapture = ToolCapture.NOT_APPLICABLE

    async def call_tool(self, name: str, arguments: dict | None = None):
        """Invoke the underlying session's tool and record the call."""
        result = await self._session.call_tool(name, arguments)
        result_value, result_available = _extract_result_text(result)
        self.recorded_calls.append(
            ToolCall(
                name=name,
                arguments=arguments,
                result=result_value,
                args_available=arguments is not None,
                result_available=result_available,
            )
        )
        self.tool_capture = ToolCapture.RECORDED
        return result

    def finalize_no_tools(self) -> None:
        """Mark that the model completed without invoking any tool (FR-11)."""
        if not self.recorded_calls:
            self.tool_capture = ToolCapture.NONE_INVOKED

    def mark_not_applicable(self, *, reason: str = "") -> None:
        """Mark that the call errored before the tool phase (FR-11)."""
        self.tool_capture = ToolCapture.NOT_APPLICABLE


async def run_cell_with_mcp(*, session, invoke) -> MCPSessionWrapper:
    """Run a model invocation with MCP tool-call capture attached.

    `invoke` is an awaitable taking the wrapper; it performs the model call and
    uses `wrapper.call_tool` for any tool invocation. The wrapper's ToolCapture
    is finalized to NONE_INVOKED if the invocation completes without any tool
    call, or NOT_APPLICABLE if the invocation raises before the tool phase.
    """
    wrapper = MCPSessionWrapper(session=session)
    try:
        await invoke(wrapper)
    except Exception:
        if not wrapper.recorded_calls:
            wrapper.mark_not_applicable()
        raise
    else:
        wrapper.finalize_no_tools()
    return wrapper
