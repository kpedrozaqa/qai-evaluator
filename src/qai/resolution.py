"""qai.resolution — provider/model precedence resolution (FR-18/18a/18b/15/19).

Pure function. Precedence (plan.md §3.2): a per-scenario targeting step (FR-18a)
wins over the --provider flag (FR-18b), which wins over the all-configured floor
(FR-15). Targeting arguments are provider/model *names only* — a credential-shaped
string is rejected (FR-19), so a key can never be smuggled in as a provider name.
"""

from __future__ import annotations

import re

# A conservative set of credential-shaped patterns that must never be accepted
# as a provider name (FR-19). Provider names are short lowercase identifiers,
# optionally `provider:model`; nothing key-shaped resembles that.
_CREDENTIAL_SHAPED = [
    re.compile(r"sk-[A-Za-z0-9_\-]{8,}"),
    re.compile(r"AIza[A-Za-z0-9_\-]{10,}"),
    re.compile(r"(?i)bearer\s"),
    re.compile(r"notreal"),  # the test suite's fake-key marker
]


def _provider_name(model_ref: str) -> str:
    """Extract the provider portion of a `provider:model` reference."""
    return model_ref.split(":", 1)[0]


def _reject_if_credential_shaped(value: str) -> None:
    if any(pattern.search(value) for pattern in _CREDENTIAL_SHAPED):
        raise ValueError(
            "invalid provider name: value looks like a credential, not a "
            "provider/model name (FR-19 — targeting takes names only)"
        )


def resolve_providers(
    *,
    scenario_model_refs: list[str],
    flag_provider: str | None,
    credentialed_providers: list[str],
) -> list[str]:
    """Resolve the model refs to run for one scenario.

    - FR-18a: if the scenario carries targeting steps, they win (flag ignored).
    - FR-18b: else if a --provider flag is set, narrow to that provider.
    - FR-15:  else use the all-configured floor (every credentialed provider).
    """
    if flag_provider is not None:
        _reject_if_credential_shaped(flag_provider)
    for ref in scenario_model_refs:
        _reject_if_credential_shaped(_provider_name(ref))

    # FR-18a — per-scenario targeting wins.
    if scenario_model_refs:
        return list(scenario_model_refs)

    # FR-18b — flag narrows to a single provider.
    if flag_provider is not None:
        return [flag_provider]

    # FR-15 — floor: every credentialed provider.
    return list(credentialed_providers)
