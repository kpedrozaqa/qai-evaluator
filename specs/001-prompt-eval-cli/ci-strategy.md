# CI Strategy: Prompt Evaluation CLI (qai-evaluator)

**Feature ID**: `001-prompt-eval-cli`
**Owner**: devops
**Version**: 0.1
**Status**: approved
**Aligned with**: plan.md v1.2, security-review.md v0.3, test-plan.md v0.1
**Closes**: security-review F-01 (betterleaks gate wired), F-07 (dep vulnerability scan)

---

## 1. Pipeline stages

| # | Stage | Tool | Triggers | Pass criteria | Blocks merge? | Notes |
|---|---|---|---|---|---|---|
| 1 | Secret scan | betterleaks (Docker: `ghcr.io/betterleaks/betterleaks:latest`) | push, PR | 0 findings | YES — hard gate, no `continue-on-error` | Coverage: `src/`, `tests/fixtures/`, `.env.example`, `specs/` (incl. `.feature`/template/schema). See §3. |
| 2 | Lint / format | ruff (lint + format check) | push, PR | 0 errors, 0 format violations | YES | `ruff check .` + `ruff format --check .`. Quality gate. |
| 3 | Dependency vulnerability scan | pip-audit | push, PR | 0 high/critical CVEs | YES — hard gate | Scans the installed project dep set (OWASP A06). See §3. |
| 4 | Unit + integration + E2E tests | pytest (`tests/`) | push, PR | 100% non-deferred pass; skip/xfail OK; ≥ 80% coverage on changed lines | YES | Matrix: macOS-latest × Python 3.11/3.12/3.13; ubuntu-latest × Python 3.11/3.12/3.13; windows-latest × Python 3.11/3.12/3.13. Install via `pip install -e '.[dev]'`. No real provider credentials. Deferred stubs TC-008/009 [WORDING-PENDING] and TC-052 [OLLAMA-PENDING] run as skip/xfail — NOT counted as failures. P0 security negatives (TC-SEC-01/02/03) and TC-065 (file:// HTML) run on every PR. |
| 5 | Coverage threshold | coverage.py (via pytest-cov) | push, PR | ≥ 80% line coverage on changed lines overall; fails hard below threshold | YES | Run as part of the test job (`--cov=src/qai --cov-fail-under=80`). |

**No deploy job exists for this feature** — `qai-evaluator` is a locally-installed CLI, not a hosted service. There is no staging or production deployment. The pipeline terminates at the test/scan/quality gate.

---

## 2. OS × Python matrix

The test job runs all stages across this matrix (C1 from plan.md §6 / test-plan.md §7):

| OS | Python versions | Runner |
|---|---|---|
| macOS | 3.11, 3.12, 3.13 | `macos-latest` |
| Linux | 3.11, 3.12, 3.13 | `ubuntu-latest` |
| Windows | 3.11, 3.12, 3.13 | `windows-latest` |

**9 matrix cells total.** Platform-sensitive test categories (test-plan.md §7):
- Path handling (file discovery, `--json`/`--html` output paths, F-04 path sanitisation)
- `NO_COLOR` / non-TTY detection across OS terminal emulators / CI runners
- `file://` URL construction in TC-065 (Windows `file:///C:/…` vs POSIX `file:///home/…`)

The full suite runs on all 9 cells. Because provider-adapter/MCP logic and assertion vocabulary are pure Python with no OS-sensitive behaviour, the additional matrix cells add minimal cost while giving real cross-OS coverage for the three sensitive categories above.

Secret scan, lint, and dep scan run **once on ubuntu-latest** (not per-matrix-cell) — these are content checks, not OS-sensitive.

---

## 3. Security gates (OWASP-aligned)

### Gate 1 — betterleaks secret scan (closes security-review F-01, OWASP A02/A06)

**Status**: wired in `.github/workflows/ci.yml` (stage 1). No `continue-on-error`.

**How betterleaks is provisioned in CI**: the published Docker image `ghcr.io/betterleaks/betterleaks:latest` is pulled and run as a container step on the Linux runner. This avoids Go toolchain installation, build time, and binary portability concerns (the local binary at `/Users/karinapedroza/betterleaks/betterleaks` is macOS/ARM-only). The Docker image is the betterleaks project's official distribution channel (see README: `docker pull ghcr.io/betterleaks/betterleaks:latest`).

**Coverage requirement** (from security-review.md §3 + state.md Tooling notes — mandatory):
- `src/qai/` — production source
- `tests/fixtures/` — `.feature` files, prompt-template files, JSON-schema fixtures, any committed sample reports
- `.env.example` — must contain placeholder values only; scanned to enforce that
- `specs/001-prompt-eval-cli/` — spec documents (`.feature` syntax in examples, step sketches)

Scanner command: `betterleaks dir . -v` (scan the full repo working tree; the `.gitignore` already excludes `.env`/`.env.*`).

**Allowlist policy**: no allowlist entry may silence a real-looking secret without the human's explicit written consent logged in `state.md` (CONVENTIONS §7 / state.md Tooling notes). The `.env.example` file uses `KEY=` (empty value) placeholders which should produce 0 findings by design.

**Pre-commit hook**: `.pre-commit-config.yaml` (delivered alongside this strategy) wires betterleaks via Docker so local developers without a Go toolchain can still run it. See §5.

**Provisioning note for the human**: CI provisioning via Docker is fully self-contained and requires no human setup step. The human's mandatory pre-merge action (clean betterleaks run over `src/qai/`, `tests/fixtures/`, `.env.example`) described in security-review.md §6.4 and state.md is SEPARATE from CI — the human runs their local binary directly; CI runs the Docker image in parallel. Both must be clean.

### Gate 2 — dependency vulnerability scan (closes security-review F-07, OWASP A06)

**Tool**: `pip-audit` — queries PyPI's advisory database (OSV) for known CVEs in the installed dep set.

**Command**: `pip-audit` (run after `pip install -e '.[dev]'`; audits the full installed environment including transitive deps).

**Fail criterion**: any vulnerability of severity HIGH or CRITICAL blocks the build. Medium/low are reported as warnings, not blockers (configurable via `--ignore-vuln` allowlist if a finding is a known false-positive with a documented reason — human sign-off required before adding any allowlist entry).

**Trigger**: push and PR (same as the test job, so a newly introduced dep with a known CVE is caught immediately).

### Gate 3 — SAST / lint (OWASP A03/A04)

**Tool**: `ruff` — covers linting (pyflakes-equivalent rules, import order, complexity) and format checking. For this Python CLI there is no SAST tool that produces OWASP-level high/critical findings comparable to Semgrep/Bandit at the code pattern level; the security controls (F-02 redaction, F-03 autoescape) are verified by the test suite (TC-SEC-01/02) not a static rule. Adding Bandit as a non-blocking informational scan is tracked in §6 Open items.

**Pass criterion**: `ruff check .` exits 0 (0 lint errors); `ruff format --check .` exits 0 (no format violations). Blocks merge.

---

## 4. P0 security tests and mandatory test coverage

The following test cases are P0 (test-plan.md §3, test-cases.md) and MUST pass on every PR — they are not deferred, not skipped, and not xfail:

| TC-ID | What it verifies | OWASP / security-review |
|---|---|---|
| TC-SEC-01 | Auth-failure key-leak: fake key absent from all 4 sinks (stdout + JSON + HTML + stderr) in one test | F-02, NFR-Security-01, A02/A05 |
| TC-SEC-02 | Malicious-payload HTML-inert: `<script>`/`onerror=` in model/tool output render as escaped entities, zero external refs | F-03, F-08, A03 |
| TC-SEC-03 | Secret-scan-clean fixtures: `.env.example` + all committed fixture files pass the pattern scan | F-01 coverage requirement, A02 |
| TC-065 | File:// HTML no-server: full report renders from a single file with no HTTP server and no network | F-08, Story 4 AC8 |

TC-SEC-03 in the Python test suite does a pattern-based scan (regex over fixture content). The CI betterleaks Docker step is the authoritative scanner gate (Gate 1 above). Both must pass.

---

## 5. Pre-commit hook configuration

File: `.pre-commit-config.yaml` (delivered alongside this strategy).

The pre-commit hook wires betterleaks via Docker so it runs before every commit on a developer machine, whether or not a Go toolchain is installed locally. It also wires ruff for lint/format pre-commit.

The human must run `pip install pre-commit && pre-commit install` once after cloning to activate the hooks. This is a one-time setup step, not a per-commit task.

---

## 6. Quality gates summary — what blocks merge vs. what warns

| Gate | Blocks merge | Warns only |
|---|---|---|
| betterleaks secret scan (0 findings) | YES — no `continue-on-error` | — |
| pip-audit dep scan (HIGH/CRITICAL CVEs) | YES | medium/low CVEs warn |
| ruff lint (`ruff check .` exits 0) | YES | — |
| ruff format (`ruff format --check .` exits 0) | YES | — |
| pytest (any non-deferred failure) | YES | skip/xfail are fine |
| coverage threshold (< 80% on changed lines) | YES | — |
| TC-SEC-01/02/03 and TC-065 run on every PR | YES (they are part of pytest run — not special-cased) | — |

**Skips and xfails are not failures.** The three deferred stubs (TC-008/009 [WORDING-PENDING], TC-052 [OLLAMA-PENDING]) are marked with pytest `skip`/`xfail` decorators in the SDET-authored test code. `pytest` exits 0 when the only non-passes are skip/xfail. No CI configuration suppresses or special-cases them — they are handled purely by the pytest marker mechanism.

---

## 7. Open items

| Item | Owner | Priority |
|---|---|---|
| Add Bandit as a non-blocking informational SAST scan (A03/A04 depth) | devops | low |
| Pin betterleaks Docker image to a digest-locked tag (not `:latest`) once a stable release tag is published upstream | devops | low |
| If the human requires the pre-commit hook to run without Docker (e.g. air-gapped dev machine), the alternative is `brew install betterleaks` on macOS or building from source with Go 1.25+ | human / devops | low |
