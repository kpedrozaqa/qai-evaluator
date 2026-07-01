"""qai.credentials — the single .env → Credentials choke-point (plan.md §3.2).

This is the only place keys enter the process. It never logs or prints a key
value (FR-01/FR-02). Provider eligibility is governed by credential presence
(FR-15): a provider whose key is absent from .env is simply absent from the
credentialed set — no crash, no error (FR-16).
"""

from __future__ import annotations

from pathlib import Path

from qai.models import Credentials

# Map each supported provider to the .env variable name(s) that credential it.
# Names only — no values, ever. (Ollama is intentionally absent: it is deferred
# and, per plan §3.4a, would gate on reachability rather than a credential.)
_PROVIDER_ENV_VARS: dict[str, tuple[str, ...]] = {
    "openai": ("OPENAI_API_KEY",),
    "anthropic": ("ANTHROPIC_API_KEY",),
    "google": ("GOOGLE_API_KEY", "GEMINI_API_KEY"),
}


def _parse_env_file(env_path: Path) -> dict[str, str]:
    """Parse a .env file into a plain dict. Read-only, no interpolation."""
    values: dict[str, str] = {}
    if not env_path.exists():
        return values
    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        name, _, value = line.partition("=")
        values[name.strip()] = value.strip().strip('"').strip("'")
    return values


def load_credentials(env_path: Path | str | None = None) -> Credentials:
    """Load provider credentials from a .env file into an immutable Credentials.

    A provider appears in `Credentials.providers` only if a non-empty key for it
    is present in the file. The key value is stored on the returned object (for
    the adapter layer) but is NEVER written to any output sink here.
    """
    if env_path is None:
        env_path = Path.cwd() / ".env"
    env_path = Path(env_path)

    raw = _parse_env_file(env_path)

    providers: dict[str, str] = {}
    for provider, var_names in _PROVIDER_ENV_VARS.items():
        for var in var_names:
            value = raw.get(var, "").strip()
            if value:
                providers[provider] = value
                break

    return Credentials(providers=providers)
