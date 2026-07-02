# Feature State: Prompt Evaluation CLI (qai-evaluator)

**Feature ID**: `001-prompt-eval-cli`
**Branch**: `001-prompt-eval-cli`
**Created**: 2026-06-28
**Coordinator**: team-coordinator
**Current gate**: 3 — APPROVED; code green @ sha dc4a246 (62 pass/3 skip/1 xfail); review findings fixed; plan v1.2 + security-review v0.3 in; working toward Gate 4
**Current status**: CI (devops) + ux pre-Gate-4 verification in flight — last two items before Gate 4. **REQUIRED HUMAN PRE-MERGE ACTION (surface at Gate 4):** run betterleaks over `src/qai/`, `tests/fixtures/`, `.env.example` — §7 secret gate not yet auto-wired (security-review F-01); clean run mandatory before merge. devops is wiring betterleaks into CI/pre-commit to close F-01.

## Deliverables index

| Document | Owner | Path | Version | Status |
|---|---|---|---|---|
| Functional spec | business-analyst | `specs/001-prompt-eval-cli/spec.md` | 0.5 | approved (Gate 1, 2026-06-29) |
| UX spec | ux-engineer | `specs/001-prompt-eval-cli/ux-spec.md` | 0.4 | Gate-4 verification complete 2026-07-02 @ e8cf404 — APPROVED (double-print blocker resolved; 3 cosmetic items non-blocking) |
| Technical plan | architect | `specs/001-prompt-eval-cli/plan.md` | 1.2 | approved (Gate 2, 2026-06-30) — providers: OpenAI/Anthropic/Gemini firm; Copilot not-viable; Ollama tentative (§8 item 5). v1.2 (2026-07-01): §3.2 concurrency reconciled to built code — sequential execution ratified, bounded-async deferred (does not reopen Gate 2). |
| DB design | dba | `specs/001-prompt-eval-cli/db-design.md` | – | n/a |
| Security review | security-engineer | `specs/001-prompt-eval-cli/security-review.md` | 0.3 | code review @ 53fef63 — APPROVE-WITH-CHANGES; conditional on CSP one-liner commit + clean human betterleaks run (F-01) |
| Test plan | qa-engineer | `specs/001-prompt-eval-cli/test-plan.md` | 0.1 | approved (Gate 3, 2026-06-30) |
| Test cases | qa-engineer | `specs/001-prompt-eval-cli/test-cases.md` | 0.1 | approved (Gate 3, 2026-06-30) — 3 mandatory P0 security negatives + TC-065 file:// test present |
| CI strategy | devops | `specs/001-prompt-eval-cli/ci-strategy.md` | 0.1 | delivered — pipeline files at `.github/workflows/ci.yml`, `.pre-commit-config.yaml`; F-01 wired (betterleaks Docker gate); F-07 wired (pip-audit); 3×3 OS×Python matrix |
| Automated tests | sdet | `tests/` | 0.1 | committed sha bcbcbe0 — red state CONFIRMED (60 behavioral fail; 2 fixture-cleanliness pass by design; 3 deferred skip/xfail); betterleaks-equivalent scan clean |
| Production code | developer | `src/qai/` | 1.1 | committed sha dc4a246 — JSON parity fields (assertion category, skip_reason, error.kind+redacted msg, response_text) made JSON-safe via outcome-gated defensive coercion + CSP base-uri/form-action hardening; suite GREEN (62 pass / 3 skip / 1 xfail / 0 fail); human betterleaks run still required (F-01) |

## Classification

- **ux-engineer required: yes** — This is a user-facing CLI per CONVENTIONS §11. It exposes multiple user-facing commands (run all tests, run a single named test case, view/produce a report) and is an interactive multi-step workflow a human walks through (author `.feature` files → run → inspect report). The CLI clause and multi-step-workflow clause both apply. ux-engineer will pair with the BA before Gate 1 and re-engage before Gate 4.

## Tooling notes

- **Secret scanning (pre-commit gate) — decision: `betterleaks` (reconciled 2026-06-30; supersedes the earlier interim `gitleaks` pick).** betterleaks is the CONVENTIONS §7/§10 team-preferred tool; the security-engineer's earlier gitleaks recommendation was interim and has been withdrawn in favor of it (security-review.md §3, v0.2). The Go-toolchain friction that drove the interim gitleaks pick is resolved: per the security review, a working betterleaks binary is available locally and the team has **no** build/Go-toolchain/distribution task. Provenance note (coordinator): this is recorded as a conventions-aligned tooling decision reconciled this session via the coordinator; it is **not** logged as a separately coordinator-verified verbatim human directive (an earlier security-review draft over-stated it as a pre-existing human mandate — that was corrected in v0.2, which now defers the authoritative logging to here).
  - **Status:** betterleaks is **not yet wired** into this repo's pre-commit hook or a blocking CI job → security-review.md **F-01 (high)**, an ACTION ITEM for devops/developer, required before **Gate 4** (NOT a Gate-2 blocker). Until wired, the §7 gate is not mechanically enforced; an interim manual `git grep` over the tracked files returned 0 secret-shaped matches (stopgap only).
  - **Coverage requirement:** the wired scanner MUST cover source, `.feature` files, prompt-template files, JSON-schema fixtures, AND report-output fixtures (sample JSON/HTML reports) — not just `src/`. `.env.example` (allowed by `!.env.example`) must hold placeholders only and be scanned. No allowlist entry may silence a real-looking secret without the human's explicit written consent logged here (§7).

## Reference material (read-only, do NOT copy code / add as deps without human approval)

- `/Users/karinapedroza/promptfoo` — prior art for CLI UX, eval/report data model, report output format.
- `/Users/karinapedroza/betterleaks` — team-preferred secret scanner (see Tooling notes).

## Raw human intent (input to business-analyst)

qai-evaluator: a CLI to test/evaluate prompts against multiple LLM providers. Modeled on promptfoo (not a fork). Four explicit improvements:

1. **Safer**: API keys/secrets in `.env` (already gitignored), never committed, never hardcoded in code/fixtures/specs. HARD requirement — flag to security-engineer.
2. **Easier to use**: test cases authored as Cucumber/Gherkin `.feature` files. User can run a single named test case OR all test cases in one invocation (cucumber-js tag / scenario-name filtering semantics).
3. **Reporting**: human-readable summary of prompt-vs-model results, similar in spirit to promptfoo's report, PLUS one addition promptfoo lacks — for every model call the report must show which tools were invoked during that call (surface MCP tool-call traces), so the human can validate their own MCP server behavior.
4. **Models**: "test prompts against all available models" = whichever providers/models the user has credentials for in `.env`, NOT literally every model that exists. Legitimate NEEDS-CLARIFICATION for the BA if unclear, but do not block bootstrap.

## Technical constraints (input to architect — apply at plan.md time)

Logged by coordinator from human input on 2026-06-29. These are binding constraints on the architect's eventual `plan.md`; they are captured now so they are not lost, but they do NOT authorize starting `plan.md` before Gate 1 closes.

- **C1 — Platform-agnostic.** The solution MUST be platform-agnostic (cross-OS: macOS / Linux / Windows at minimum). Verbatim human phrasing: "It must be platform agnostic."
- **C2 — Not Node.js / JavaScript runtime.** The implementation runtime MUST NOT be Node.js / JavaScript. Verbatim human phrasing: "I would not like to use node because I built a similar tool at work." This is a deliberate technical preference (the human has already built a similar tool with Node at their job and does not want to repeat that), NOT a knowledge gap — the architect should treat it as a firm exclusion and propose a platform-agnostic non-Node runtime/stack at plan.md time. Note for the architect to reconcile: the BA's raw-intent references to "cucumber-js tag / scenario-name filtering semantics" (§raw intent point 2) describe the *filtering semantics to emulate*, not a mandate to use the JS Cucumber implementation — C2 means the Gherkin/BDD execution layer must be satisfied by a non-Node toolchain (e.g., a Cucumber/Gherkin implementation in the chosen language). Architect to resolve at plan.md.


## 2026-06-29T17:10:00Z — team-coordinator — GATE 1 APPROVED by human; invoking architect ‖ security-engineer

=== GATE 1 APPROVAL ===
- Gate: 1 (functional + UX spec co-approval, CONVENTIONS §4 item 1)
- Deliverables approved: spec.md v0.5 + ux-spec.md v0.2 (presented together)
- Approver: human (via team-coordinator interface — the human typed, verbatim in response to the coordinator-presented Gate-1 prompt: "The spec is approved, continue.")
- Date: 2026-06-29
- Outcome: APPROVED. No change requests. Non-blocking items (Q2 tag-selection, Q4 MCP-detail depth, and the §9.1/§9.2/§9.4 step-phrase WORDING ratification) carry forward into later work, not reopened.

=== GATE 2 APPROVAL ===
- Gate: 2 (technical plan + security review)
- Deliverables approved: plan.md v1.1 + security-review.md v0.2 (presented together)
- Approver: human (via team-coordinator interface — verbatim to the Gate-2 prompt: "The plan is approved. Continue.")
- Date: 2026-06-30
- Outcome: APPROVED. Prior in-iteration change request (name providers explicitly) was already folded into plan.md v1.1 before approval. Carry-forward (non-blocking, not reopened): scanner = betterleaks (not yet wired → security-review F-01, Gate-4 action item); SDET negative tests named in security-review.md v0.2 (auth-failure key-leak; malicious-payload XSS-inert; .env.example secret-scan); developer/devops residual asks (CSP <meta>, ReDoS timeout, output-path sanitization, TLS-only, file perms, MCP-URL validation); BA spec-nuance open item — FR-15 non-credential availability path for Ollama (plan §8 item 5); doc-ownership (README vs --help) unassigned; step-phrase wording (§9.1/§9.2/§9.4) still a BA+QA pass.

=== CREDENTIAL-STORAGE CONSULT — CLOSED (no change) ===
- Read-only discussion consult (architect / security-engineer / ux-engineer) on whether anything beats plaintext `.env` for credential storage (OS keychains, secrets managers, encrypted-at-rest). Per coordinator relay, all three recommended KEEPING FR-01 as-is for this tool's local-single-user threat model + non-engineer persona scope; a more-secure store (keychain/secrets-manager) is at most an optional future enhancement, not the v1 default. RESOLUTION: FR-01 stays, no spec change. Thread closed — not an open item. (Coordinator did not independently read the three opinion transcripts; closure attributed to the relay. Consistent with the human approving the plan, which retains FR-01.)

=== GATE 3 APPROVAL ===
- Gate: 3 (test plan + test cases)
- Deliverables approved: test-plan.md v0.1 + test-cases.md v0.1 (presented together)
- Approver: human (via team-coordinator interface — verbatim to the Gate-3 prompt: "Approved.")
- Date: 2026-06-30
- Outcome: APPROVED. Pre-gate fix applied first: stale TC-040→TC-065 reference in test-plan.md §8 corrected (file:// HTML no-server test is TC-065). Carry-forward (non-blocking): SDET writes TC-008/TC-009 [WORDING-PENDING] and TC-052 [OLLAMA-PENDING] as skipped/xfail stubs so they don't block the run; betterleaks must run clean before any commit (F-01, binary available, human runs manually); SDET flags any fixture paths needing scan coverage. Minor bookkeeping: index tally (43 TCs) vs on-disk row count (~61) unreconciled — coverage intact, cosmetic only.

- summary: Gate 1 approved. Per CONVENTIONS §4 / §11 the canonical parallel pair (architect ‖ security-engineer) is now invoked together. Updated header (Current gate: 1 — APPROVED; Current status: planning) and deliverable index (spec.md v0.5 approved, ux-spec.md v0.2 approved, plan.md + security-review.md in progress). Architect (owner of plan.md) is invoked to produce the technical plan under the binding constraints C1 (platform-agnostic / cross-OS) and C2 (implementation runtime MUST NOT be Node.js/JavaScript — firm exclusion, deliberate human preference) logged in the "Technical constraints" section, and must address the architect-directed open cross-agent feedback: FR-12 MCP tool-call detail feasibility (name MUST vs. name+args+output SHOULD/Q4); FR-04b/FR-18a step-phrase parsing feasibility under a non-Node Cucumber-compatible toolchain (detect both-modes/neither; compose targeting step without collision); the ux-engineer non-TTY/CI-safe progress-output requirement (ux-spec §4 — real implementation fork, not cosmetic); and the FR-14a/FR-14b tech-free-by-design note (architect owns templating/JSON/file-path choices; QA tests the static-HTML no-server local-open boundary vs. backlog 003). dba is the architect's call to invoke IF persistence is needed — not the coordinator's to invoke directly. Security-engineer (owner of security-review.md) is invoked in parallel to review the plan through the OWASP lens, with the standing secrets requirement (FR-01/FR-02/NFR-Security-01: no key in code/fixtures/specs/output/report; per-provider missing-credential is a skip not a crash; auth-failure error paths must never echo key fragments) and the unresolved secret-scanner tooling decision (betterleaks preferred but no binary/no Go toolchain; gitleaks fallback also not installed — security-engineer to decide which to build/install and wire as the pre-commit gate, and to confirm the scanner covers .feature files and report-output fixtures, not just source).
- input: human Gate-1 approval ("The spec is approved, continue."); spec.md v0.5; ux-spec.md v0.2; state.md Technical constraints C1/C2 + Open feedback (architect/security items); Tooling notes (scanner undecided).
- output: invoking architect ‖ security-engineer in parallel (one batch). Coordinator does not edit plan.md/security-review.md.
- next: on both returns, read plan.md + security-review.md, update the deliverable index + In flight, resolve any cross-agent feedback they raise, and assess Gate-2 readiness. Relay to the human (one at a time) any clarifying question either agent surfaces. STOP at Gate 2 for human approval before invoking qa-engineer. Architect may invoke dba mid-pass if persistence is needed.
- artifacts: specs/001-prompt-eval-cli/state.md

## 2026-06-29T17:40:00Z — team-coordinator — architect + security-engineer parallel pass failed to deliver (infra stalls); re-invoking both fresh

- summary: Status-checked the canonical parallel pair invoked at Gate-1 approval. Verified DIRECTLY on disk: neither plan.md nor security-review.md exists; the most recent agent activity in state.md is only the "Technical constraints" section header (line ~47) — i.e. NEITHER the architect NOR the security-engineer logged even a start entry, so neither wrote anything durable. The security-engineer instance was reported killed mid-write (last words about the scanner-absence being itself a finding, before "Let me write the security review now") — it never delivered security-review.md nor logged. The architect instance produced no plan.md and no log entry after a long interval; treating it as stalled/dead (a live instance would almost certainly have at least logged a start entry by now), so re-invoking it is safe — there is no durable partial work to collide with. Re-invoking BOTH fresh as the same parallel pair. Carrying the same binding inputs as the first invocation (C1 platform-agnostic; C2 non-Node runtime; the four architect-directed feedback items; the secrets requirement + scanner decision + OWASP/HTML-injection focus). NEW emphasis to security-engineer per the killed instance's own in-flight reasoning: the scanner ABSENCE (no betterleaks binary, no Go toolchain on PATH, no gitleaks installed) is itself a documented gap/finding to REPORT in security-review.md + log in Tooling notes — it must NOT attempt to install Go / build betterleaks / install gitleaks mid-review; it recommends the remediation as an action item, it does not perform the install in this pass.
- input: direct ls of specs/001-prompt-eval-cli/ (no plan.md, no security-review.md); grep of state.md agent log (no architect/security start entries); coordinator status relay.
- output: re-invoking architect ‖ security-engineer (fresh). No coordinator edits to plan.md/security-review.md.
- next: on returns, read both deliverables, update deliverable index + In flight, reconcile cross-agent feedback, assess Gate-2 readiness, STOP at Gate 2 for human approval. Relay any single clarifying question per agent, one at a time.
- artifacts: specs/001-prompt-eval-cli/state.md

## 2026-06-30T07:15:00Z — security-engineer — START entry (durability marker, per coordinator instruction after 2 prior infra kills)

NOTE: This is a coordinator-requested durability marker, not a normal progress entry (CONVENTIONS §3 default suppresses these; the coordinator explicitly overrode for this case so an interruption leaves a trace). Delivery + decision entries follow on completion.

- summary: security-engineer (attempt 3) started on security-review.md for 001-prompt-eval-cli at base sha cdb48f9. Read CONVENTIONS.md, spec.md v0.5, ux-spec.md v0.2, state.md, and the security-review template. Confirmed (read-only) the scanner state on this machine: `go not found`, `gitleaks not found`, `betterleaks not found`; `/Users/karinapedroza/betterleaks` is Go SOURCE only (cmd/, go.mod, Makefile, no built binary). NO scanner is runnable this pass — this absence is being reported as a finding, NOT fixed (no install/build performed). plan.md is ABSENT (architect still in flight) so this review is written against spec.md security requirements + constraints C1/C2; a plan-specific re-review is required once plan.md v1 lands. Manual grep over the 5 tracked files used as an interim secret check only.
- input: CONVENTIONS.md; spec.md v0.5 (FR-01/FR-02/FR-03/FR-15/FR-16/FR-17/FR-19, NFR-Security-01); ux-spec.md v0.2 (report sinks C5/C6/C7); state.md Tooling notes + Raw human intent pt 1; security-review template.
- output: writing security-review.md v0.1 (in progress at this marker).
- next: deliver security-review.md, bump deliverable index row, log scanner decision in Tooling notes, add Decisions line, raise Open feedback for critical/high findings + scanner-absence action item.
- artifacts: specs/001-prompt-eval-cli/security-review.md, specs/001-prompt-eval-cli/state.md

## 2026-06-30T07:20:00Z — architect — START entry (durability marker, per coordinator instruction after 2 prior infra kills)

NOTE: Coordinator-requested durability marker, not a normal progress entry (CONVENTIONS §3 default suppresses these; coordinator explicitly overrode so an interruption leaves a trace). Delivery + decision entries follow on completion.

- summary: architect (attempt 3) started on plan.md for 001-prompt-eval-cli at base sha cdb48f9. Read CONVENTIONS.md, spec.md v0.5, ux-spec.md v0.2, state.md, and templates/plan.md. Surveyed the machine: greenfield repo (only specs/ + README tracked). Toolchain probe — Python 3.14.2 ON PATH (venv + tomllib stdlib OK); Go/Rust/Java/.NET ABSENT; Ruby 2.6 (stale); Node 20 present but excluded by C2. Chosen stack: **Python 3.11+** (the only mature, cross-OS, non-Node runtime present), with **behave** as the C2-compliant Gherkin/BDD execution layer. dba assessment in progress (leaning NO persistence — stateless run → report). plan.md being written now.
- input: CONVENTIONS.md; spec.md v0.5 (all FRs/NFRs); ux-spec.md v0.2 (journeys, C1-C7 surfaces, §4 latency/non-TTY, §5 a11y); state.md (C1/C2, four architect-directed feedback items, Tooling notes, Reference material); templates/plan.md; live toolchain probe.
- output: writing plan.md v0.1 (in progress at this marker).
- next: deliver plan.md, bump deliverable index row, add Decisions lines (one per substantive tech choice), resolve the four architect-directed feedback items in-plan, file cross-agent feedback if any, state dba decision explicitly.
- artifacts: specs/001-prompt-eval-cli/plan.md, specs/001-prompt-eval-cli/state.md

## 2026-06-30T09:00:00Z — team-coordinator — re-invoked architect+security pair also died (rate-limit interruption); re-invoking both fresh (attempt 3)

- summary: Resumed after a rate-limit reset (new day 2026-06-30). Verified DIRECTLY on disk + state.md: still NO plan.md, security-review.md, or db-design.md, and NO architect/security start log entry beyond my own re-invocation note — the second (fresh) architect ‖ security-engineer pair produced no durable output before the rate-limit event interrupted the session. state.md confirmed intact (76 lines, all key sections present: Deliverables index, Technical constraints C1/C2, Open feedback, Tooling notes, GATE 1 APPROVAL row). Re-invoking BOTH fresh a third time as the same canonical parallel pair, reusing the inputs already logged (do not re-derive): C1 platform-agnostic + C2 non-Node runtime; the four architect-directed feedback items (FR-12 MCP detail feasibility; FR-04b/FR-18a step-phrase parsing; non-TTY/CI-safe progress; tech-free FR-14a/FR-14b report files); the secrets requirement (FR-01/FR-02/NFR-Security-01) + scanner decision (scanner ABSENCE is itself a finding to report, NOT to fix mid-review) + OWASP/HTML-injection focus. Instructed both to log a start entry EARLY so any future interruption leaves a durable trace. Per human direction (via coordinator): push to Gate-2 readiness WITHOUT intermediate check-ins — only surface on (a) both deliverables done + cross-agent feedback reconciled + ready to present Gate 2, (b) a genuine human clarifying question, or (c) a hard blocker.
- input: direct ls + state.md grep (no deliverables, no start entries); rate-limit reset.
- output: re-invoking architect ‖ security-engineer (fresh, attempt 3). No coordinator edits to plan.md/security-review.md.
- next: on returns, read both deliverables, update deliverable index + statuses, reconcile cross-agent feedback, assess Gate-2 readiness; STOP at Gate 2 for human approval.
- artifacts: specs/001-prompt-eval-cli/state.md

## 2026-06-30 — qa-engineer — test-plan.md v0.1 + test-cases.md v0.1 delivered; Gate-3 sign-off

- decision: **Gate-3 readiness: SIGNED OFF.** test-plan.md v0.1 (strategy, pyramid, environments, entry/exit criteria, mandatory negative test specs) and test-cases.md v0.1 (43 enumerated TCs) delivered together against plan.md v1.1 and spec.md v0.5.
- TC count: 31 unit | 15 integration (+ 1 deferred/conditional TC-052 Ollama) | 9 E2E | 6 non-functional = 61 rows total; 3 mandatory P0 security negatives (TC-SEC-01 auth-failure key-leak across all 4 sinks, TC-SEC-02 malicious-payload HTML-inert, TC-SEC-03 betterleaks scan-clean); Story 4 AC8 file:// HTML no-server boundary test present as TC-065.
- Open items (non-blocking, SDET not blocked): (1) step-phrase wording [WORDING-PENDING] on TC-008/TC-009 — fixture text updates when BA+QA wording ratification pass lands; case intent unchanged. (2) Ollama deferred TC-052 [OLLAMA-PENDING] — do not implement until BA resolves FR-15 non-credential eligibility nuance (plan.md §8 item 5).
- artifacts: specs/001-prompt-eval-cli/test-plan.md, specs/001-prompt-eval-cli/test-cases.md, specs/001-prompt-eval-cli/state.md

## 2026-07-01 — sdet — failing tests committed; Gate-3 TDD delivery

- decision: framework = **pytest** (Python-native per plan.md §2/§7; `pyproject.toml` `[project.optional-dependencies] dev` entry added — human must run `pip install -e '.[dev]'` before the suite can execute).
- decision: stub package `src/qai/` created with `NotImplementedError` stubs only — tests fail on missing-module/assertion, not import-collapse.
- delivery: tests/ layout committed at sha bcbcbe0. Active-failing test count: 53 active + 3 skipped/xfail (TC-008, TC-009 [WORDING-PENDING]; TC-052 [OLLAMA-PENDING]).
- P0 security negatives implemented: TC-SEC-01 (all 4 sinks in one test), TC-SEC-02 (XSS-inert), TC-SEC-03 (pattern scan + .env.example check). TC-065 (file:// HTML no-server) implemented.
- betterleaks: NOT on PATH — could not self-check. Fixture paths requiring manual betterleaks scan before merge: `tests/fixtures/`, `.env.example`, `pyproject.toml`, `src/qai/`.
- Open feedback: pytest + dev deps not installed on this machine (no pip-installed packages beyond certifi/pip/wheel). Human must run `pip install -e '.[dev]'` (or `pip install pytest pytest-asyncio pytest-mock`) in a venv before the suite can be executed and confirmed red. Raise to devops: wire `betterleaks` scan over `tests/fixtures/` in the pre-commit hook (F-01 coverage requirement).

## 2026-06-30 — security-engineer — security-review.md v0.2 delivered (plan-level re-review)

- decision: **Gate-2 security posture: PLAN is security-acceptable to proceed to test-design** at plan.md v1.0 / sha cdb48f9. No high finding is a plan defect. F-02 (secret leak across error paths + 4 sinks) and F-03 (HTML XSS, dominant vector) are **closed by design** in plan.md (§3.1 credential confinement / redacted ResultSet; §5 Jinja2 autoescape-on + no `| safe`, §3.8 self-contained no-JS HTML). F-01 (scanner not yet wired) is a devops/developer **action item** (scanner = betterleaks, binary available, only pre-commit+CI wiring remains) — blocks Gate 4, not Gate 2. F-08/F-09 closed-by-design; F-04/F-05/F-06/F-10/ReDoS/CSP-meta are tracked developer/SDET/devops action items (none a plan-revision blocker). This is NOT a merge sign-off (Gate 4 only, after code review + clean scanner run).
- note: Tooling-notes `gitleaks` decision is SUPERSEDED → scanner is betterleaks (reconciled this session); coordinator to clean up the obsolete text. No fabricated prior human decision is asserted.
- artifacts: specs/001-prompt-eval-cli/security-review.md (v0.2), specs/001-prompt-eval-cli/state.md

## 2026-07-01 — developer — production code complete on working tree; BLOCKED on test-side click drift before commit

- delivery: `src/qai/` production code complete against tests/ @ bcbcbe0. New modules: `feature_parser.py` (behave in-process parse + malformed/silent-drop guard + prompt-source invariant), `engine.py` (run→report orchestration, load_credentials/create_adapter patch seams, F-02 redaction on error, failure isolation), and real `cli.py` (`qai list` / `qai run` Typer app). Pre-existing modules `models/credentials/plan_builder/resolution/mcp_wrapper/evaluator/reporters/progress` unchanged except as noted. Security controls in place and test-verified: F-02 redaction choke-point (build_error_cell, type-only message — no SDK text); HTML autoescape ON + CSP `<meta>` + fully self-contained (no http/https refs) + no `|safe`; ReDoS input-cap on author regex; provider/model-name-only targeting (FR-19) rejecting credential-shaped values; report file perms `S_IRUSR|S_IWUSR`; report writes as named ReportWriteError. All output sinks credential-free.
- verification: full suite proven **62 passed, 3 skipped, 1 xfailed** (== Gate-3 target) under a diagnostic-only, non-committed runtime shim that restores the removed `CliRunner(mix_stderr=…)` kwarg. Without the shim: 51 passed / 11 failed, every failure a `TypeError: CliRunner.__init__() got an unexpected keyword argument 'mix_stderr'` at test setup — i.e. NOT a production-code defect.
- **Open feedback (BLOCKER, raise to SDET via coordinator):** 12 call sites across tests/{e2e,integration,nonfunctional} use `CliRunner(mix_stderr=False)`, removed in Click ≥ 8.2 (installed: click 8.4.2, typer 0.26.8). Developer may not edit tests (CONVENTIONS §2/§6). Recommended fix, intent-preserving: SDET drops the `mix_stderr=False` kwarg (Click ≥ 8.2 separates stdout/stderr by default; `result.stderr` still works). Alt (env/devops): pin `click<8.2`. Until resolved the committed suite cannot run green in this venv; developer has NOT committed a suite that appears red-on-setup.
- betterleaks: not on PATH (unchanged from sdet/security entries) → a betterleaks run over `src/qai/` is REQUIRED before the commit is considered secret-scanned. Interim manual secret-shape scan over `src/qai/` = 0 findings; only `.env` variable NAMES appear (credentials.py), never values.
- next: coordinator routes the mix_stderr blocker to SDET; on green, developer commits (test+code diff) to the feature branch, then requests architect peer review + security-engineer code review (pre-Gate-4).

## 2026-07-01 — developer — green slice committed (sha 53fef63); pre-Gate-4 reviews requested

- delivery: full green diff committed to branch `001-prompt-eval-cli` at sha **53fef63** — `src/qai/` production code + the SDET-authored Click ≥8.2 `mix_stderr` API-drift compat fix (no assertion logic changed) in one TDD commit. Suite: 62 passed / 3 skipped (TC-008/009 WORDING-PENDING, TC-052 OLLAMA-PENDING) / 1 xfailed / 0 failed. betterleaks NOT on PATH — confirmed by inspection no key-shaped literals in src/qai/ (only `.env` variable NAMES in credentials.py); the human's betterleaks run over `src/qai/` + the modified test files remains the authoritative secret-scan gate (F-01). Architect peer review + security-engineer code review invoked (pre-Gate-4).

## 2026-07-01 — architect — pre-Gate-4 peer review @ sha 53fef63

- decision: **architect peer review at 53fef63: APPROVE-WITH-CHANGES** (2 findings). Artifact: `reviews/architect-53fef63.md`. Architecture as built conforms to plan.md layer boundaries, F-02 credential-confinement choke-point, FR-18 resolution precedence, and the outcome taxonomy.
- Finding 1 [Med]: JSON reporter must reach full per-cell detail parity with terminal/HTML (FR-14a) — DELEGATED to developer (in-flight), SDET tightening TC-029 to enforce it; not an architecture defect, architect did not touch reporters.py.
- Finding 2 [Low]: engine runs a SEQUENTIAL cell loop (engine.py:195-208) vs plan §3.2 bounded-async — RATIFIED as a v1 simplification, plan reconciled to **v1.2** (does not reopen Gate 2; human approves built behavior at Gate 4). **Confirmed: sequential execution meets NFR-Reliability-01 and breaks no spec/plan requirement** — failure isolation lives in the per-cell try/except → build_error_cell boundary in run_single_cell, not in the concurrency layer, so a cell error still never aborts siblings; the deferred 8-in-flight cap is a performance target only.
- F-01 (open): live betterleaks run over `src/qai/` + modified tests still mandatory before merge; this review's interim inspection (0 key-shaped literals) is a stopgap, not the gate.

## 2026-07-01 — security-engineer — pre-Gate-4 code review @ sha 53fef63

- decision: **security code review at 53fef63: APPROVE-WITH-CHANGES** (security-review.md v0.3, §6). 2 low findings; no merge blocker. Gate-4 sign-off is **conditional on (a)** developer committing the CSP one-liner + **(b)** a clean human `betterleaks` run over `src/qai/`, `tests/fixtures/`, `.env.example` (F-01, the mandatory human pre-merge action).
- verified IMPLEMENTED in-code: F-02 redaction choke-point (models.py:168 `build_error_cell` — type-name-only message, never `str(exc)`; every provider exception routed through it in engine.py:109-112; no key in any of the 4 sinks); F-03/F-08 HTML safety (reporters.py:235 Jinja2 autoescape ON, no `| safe`, self-contained no-network, inline CSP `<meta>`).
- CR-01 [Low] reporters.py:149 CSP missing `base-uri 'none'; form-action 'none'` — RESOLVED-PENDING-COMMIT (developer fixing now; re-verify at fix commit). CR-02 [Low] evaluator.py author-regex ReDoS wall-clock bound — DEFERRED, tracked post-v1 hardening (input-cap _MAX_REGEX_INPUT=100k present; self-DoS-only).
- no-regression rider: the in-flight JSON-parity fix MUST source new `error.kind`/`response_text` from the already-redacted cell fields, never raw SDK text — re-verify choke-point intact at fix commit.

## 2026-07-01 — sdet — TC-029 tightened + fixture gap fixed; tests on disk (uncommitted, per instruction)

- decision: framework unchanged — pytest (see 2026-07-01 delivery entry above).
- decision: TC-029 tightened to assert full per-cell JSON parity (Finding 1, FR-14a): `response_text`, `assertion_results` list with `category`/`outcome`/`detail` per entry, `skip_reason` (string for SKIPPED, null otherwise), `error` object with `kind`/`message` for ERROR (null otherwise), and explicit no-key-fragment assertion on `error.message` (F-02). Real `qai.models` objects used for FAIL/SKIPPED/ERROR cells; MagicMock retained for the simple PASS cell.
- fixture gap fixed: set `cell.skip_reason = None` explicitly in `_make_cell` (tests/unit/test_reporters_unit.py:60) and on both cells in `_make_result_set_fixture` (tests/integration/test_reporters_integration.py:39,52) — auto-vivified MagicMock was not JSON-serializable.
- final suite result: **62 passed, 3 skipped, 1 xfailed** — identical to developer baseline (no regressions, no coverage reduction). Previously-failing tests fixed: test_tc029_json_reporter_valid_json_with_keys, test_tc051_json_reporter_write_read_parity, test_tc051b_json_reporter_unwritable_path_named_error.

## 2026-07-02 — ux-engineer — Gate-4 re-verification @ sha e8cf404: APPROVED

- decision: **ux verified at e8cf404 — double-print blocker RESOLVED.** Terminal report now prints exactly once on stdout (count-verified: 1× header, 1× Summary); ERROR/PASS/FAIL/SKIPPED labels remain literal text; piped and NO_COLOR=1 paths confirmed clean. Three cosmetic items (no file-write confirmation; raw enum text in HTML Tool-capture column; TTY/non-TTY progress wording mismatch) remain open as non-blocking recommendations — they do not block Gate 4. Gate-4 UX sign-off: APPROVE.
- artifacts: specs/001-prompt-eval-cli/ux-spec.md (v0.4), specs/001-prompt-eval-cli/state.md

## 2026-07-01 — ux-engineer — Gate-4 verification @ sha dc4a246: BLOCKS (1 blocker)

- decision: **ux blocks at dc4a246 — 1 blocker finding.** Journeys 1/2/3 PASS. Journey 4 terminal report BLOCKS: `reporters.render_terminal()` uses `Console(record=True, force_terminal=False)` which still writes to stdout on each `console.print()` call AND returns the same content via `export_text()`; `cli.py:145` then calls `typer.echo()` with that returned string, printing the full report a second time on every `qai run`. Fix: have the Console write to a `StringIO` buffer (not stdout), or drop `typer.echo()` and let the console print directly. Developer fix required before Gate 4 clears.
- feedback (MAJOR, open → developer): file-write confirmation absent after `--html`/`--json` success (§3 C6/C7 specifies a confirmation line stating path written). Not a blocker.
- feedback (COSMETIC, open → developer): HTML "Tool capture" column exposes raw internal enum strings (`NOT_APPLICABLE`, `NONE_INVOKED`) — map to human-readable phrases.
- feedback (COSMETIC, open → developer): TTY progress `-> running` vs non-TTY `-> start` wording mismatch — align to one label.
- artifacts: specs/001-prompt-eval-cli/ux-spec.md (v0.3), specs/001-prompt-eval-cli/state.md

## 2026-07-01 — developer — pre-Gate-4 review findings fixed @ sha dc4a246

- decision: architect Finding 1 (FR-14a JSON parity) + security CR-01 (CSP) both addressed at **dc4a246**. JSON reporter now emits `response_text`, `assertion_results` (with `category`), `skip_reason`, and `error` (`kind`+redacted `message`). Serialization made JSON-safe by outcome-gated defensive coercion: `_skip_reason_label`/`_error_to_dict` only emit for SKIPPED/ERROR cells carrying a real `SkipReason`/`ErrorInfo` (else null), and every scalar goes through `_json_str`/`_outcome_label`/`_capture_label` which trust only a real `str` enum `.value` — a stray/auto-vivified MagicMock can never reach `json.dumps`. Verified robust against a bare-mock cell and real SKIPPED/ERROR/PASS cells. F-02 intact: `error.kind`/`message` sourced only from the already-redacted `ErrorInfo`, never raw SDK text. CSP hardened with `base-uri 'none'; form-action 'none'`. TC-029 tightened by SDET (not loosened). Suite GREEN: 62 pass / 3 skip / 1 xfail / 0 fail. betterleaks: not on PATH — no key-shaped literals in the diff (only enum labels/redacted strings); the human's betterleaks run over `src/qai/` + tests remains the authoritative pre-merge secret gate (F-01).

## 2026-07-01 — devops — ci-strategy.md v0.1 delivered; pipeline files committed

- decision: CI platform = **GitHub Actions** (`.github/workflows/ci.yml`). 4 stages: (1) betterleaks secret scan via Docker image (`ghcr.io/betterleaks/betterleaks:latest`) — closes F-01, 0 findings required, no `continue-on-error`; (2) ruff lint+format — blocks merge; (3) pip-audit dep scan — closes F-07, blocks on HIGH/CRITICAL CVEs; (4) pytest on 3×3 matrix (macOS/Linux/Windows × Python 3.11/3.12/3.13). betterleaks provisioned via Docker in CI (no Go toolchain needed); human still runs local binary for the mandatory pre-merge scan (F-01, security-review §6.4 — unchanged requirement). Pre-commit hook wired in `.pre-commit-config.yaml` (betterleaks + ruff).
- artifacts: `specs/001-prompt-eval-cli/ci-strategy.md`, `.github/workflows/ci.yml`, `.pre-commit-config.yaml`
