"""
Root conftest — shared fixtures and import-stub helpers for the qai-evaluator
test suite (feature 001-prompt-eval-cli).

All provider/MCP calls are mocked at the adapter boundary; no real network
egress is permitted from any test in this suite.
"""

from __future__ import annotations

import importlib
import os
import sys
import types
from pathlib import Path
from typing import Any
from unittest.mock import MagicMock

import pytest

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------

REPO_ROOT = Path(__file__).parent.parent
FIXTURES_DIR = Path(__file__).parent / "fixtures"
FEATURES_DIR = FIXTURES_DIR / "features"
SCHEMAS_DIR = FIXTURES_DIR / "schemas"
TEMPLATES_DIR = FIXTURES_DIR / "templates"

# Add src/ to sys.path so "import qai" resolves — but the stubs raise
# NotImplementedError, so tests that import real modules will fail loudly.
SRC_DIR = REPO_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))


# ---------------------------------------------------------------------------
# Fake key constant — deliberately NOT key-shaped (scanner-safe).
# Uses a well-known test-only prefix that betterleaks won't flag as live.
# ---------------------------------------------------------------------------

FAKE_KEY = "qai-test-placeholder-key-notreal-00000"

# A fragment that appears inside the fake key (used in leak assertions).
# This fragment is also deliberately not a real key shape.
FAKE_KEY_FRAGMENT = "notreal-00000"


# ---------------------------------------------------------------------------
# Shared domain stubs used before the developer implements the real models.
# Tests import these directly from conftest via fixtures, so they fail on
# assertion (wrong value / missing attribute) rather than ImportError.
# ---------------------------------------------------------------------------


class _Outcome:
    """Minimal Outcome stub mirroring plan.md §3.3 enum."""
    PASS = "PASS"
    FAIL = "FAIL"
    ERROR = "ERROR"
    SKIPPED = "SKIPPED"


class _ToolCapture:
    """Minimal ToolCapture stub — RECORDED | NONE_INVOKED | NOT_APPLICABLE."""
    RECORDED = "RECORDED"
    NONE_INVOKED = "NONE_INVOKED"
    NOT_APPLICABLE = "NOT_APPLICABLE"


class _PromptSource:
    """Minimal PromptSource stub — Inline | TemplateFile."""
    INLINE = "Inline"
    TEMPLATE_FILE = "TemplateFile"


@pytest.fixture
def fake_key() -> str:
    return FAKE_KEY


@pytest.fixture
def fake_key_fragment() -> str:
    return FAKE_KEY_FRAGMENT


@pytest.fixture
def features_dir() -> Path:
    return FEATURES_DIR


@pytest.fixture
def schemas_dir() -> Path:
    return SCHEMAS_DIR


@pytest.fixture
def templates_dir() -> Path:
    return TEMPLATES_DIR


@pytest.fixture
def repo_root() -> Path:
    return REPO_ROOT


# ---------------------------------------------------------------------------
# Mock adapter factory — returns a MagicMock shaped like a ProviderClient.
# Used to build mock_credentials / mock_adapters in individual tests.
# ---------------------------------------------------------------------------


def make_mock_adapter(
    *,
    outcome: str = _Outcome.PASS,
    response_text: str = "hello from mock",
    tool_calls: list[dict] | None = None,
    raises: Exception | None = None,
) -> MagicMock:
    """Return a mock ProviderClient whose .call() behaves as specified."""
    adapter = MagicMock()
    if raises is not None:
        adapter.call.side_effect = raises
    else:
        result = MagicMock()
        result.text = response_text
        result.tool_calls = tool_calls or []
        adapter.call.return_value = result
    return adapter


@pytest.fixture
def mock_adapter():
    """Default mock adapter — returns 'hello from mock', no tools."""
    return make_mock_adapter()


@pytest.fixture
def mock_adapter_factory():
    """Return the factory function for custom adapters."""
    return make_mock_adapter
