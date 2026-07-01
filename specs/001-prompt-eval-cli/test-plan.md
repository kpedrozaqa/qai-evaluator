# Test Plan: Prompt Evaluation CLI (qai-evaluator)

**Feature ID**: `001-prompt-eval-cli`
**Owner**: qa-engineer
**Version**: 0.1
**Status**: approved — Gate-3-readiness signed off (see §8)
**Based on**: spec.md v0.5, ux-spec.md v0.2, plan.md v1.1, security-review.md v0.2

> Strategy document. No test code lives here — see `test-cases.md` for the enumerated scenarios this plan governs, and `tests/**` (SDET, Gate 3) for the automated implementation.

---

## 0. Scope & inputs

This plan governs all automated and manual test design for `001-prompt-eval-cli`: a stateless Python 3.11+ CLI (`behave` + Typer + rich + Jinja2) that discovers Gherkin `.feature` scenarios, resolves provider/model targeting, executes evaluation cells against LLM providers (optionally exercising MCP tools), and renders a terminal report plus optional JSON/HTML report files. No server, no database, no persistence (plan.md §3.3).

Nothing in this codebase is implemented yet (greenfield repo, Gate 2 just closed) — there is no running app to inspect with Playwright, and Playwright/web-app analysis is N/A for a CLI feature regardless. This plan is written directly against spec.md/ux-spec.md/plan.md/security-review.md.

---

## 1. Test strategy (pyramid)

This is a CLI with no GUI/browser surface except the one static HTML file it writes (FR-14b). The pyramid is unit-heavy with a thin integration layer (provider adapters + MCP session, all mocked at the SDK boundary — plan.md §3.1's adapter layer and injected `Credentials` make this a clean seam) and a small number of E2E cases that invoke the actual `qai` console script as a subprocess.

| Layer | Goal | Coverage target | Tooling (SDET to confirm; pytest assumed per plan.md §2) | Maps to plan.md §7 tasks |
|---|---|---|---|---|
| **Unit** (broadest base) | Pure logic: plan-builder invariants (FR-04b exactly-one-prompt-source), step-vocabulary registration/collision guard, provider/model precedence resolution (FR-18a>18b>15), outcome-taxonomy enum behavior, assertion evaluators (text/regex/JSON-schema/tool-call), redaction choke-point, progress-emitter mode selection, HTML/JSON reporter pure-function rendering (given a `ResultSet`, no I/O) | ≥ 80% line coverage on changed modules (CONVENTIONS default) | pytest, no network, no filesystem beyond tmp fixtures | Tasks 2, 4, 5, 6, 7, 10 (taxonomy), 11 (mode-selection logic only), 12/13/14 (pure render functions) |
| **Integration** | Module-to-module boundaries with the SDK/transport mocked, not real provider calls: `ProviderClient.call()` against a mocked vendor SDK (OpenAI/Anthropic/Gemini), MCP `ClientSession` wrapper against a mocked/in-process MCP server double, `.env` loader against real disposable temp files (real I/O where realistic — CONVENTIONS §6/§8), `behave` parse + `qai list` against real `.feature` fixture files on a real temp filesystem, JSON/HTML reporters writing to a real temp directory and being re-read | Each new contract (adapter interface, MCP wrapper, reporter file-write) gets 1 happy + 1 failure case minimum | pytest with `unittest.mock`/`pytest-mock` for SDK boundary; real temp dirs (`tmp_path`) for file I/O; no real network egress permitted in CI | Tasks 1, 2, 3, 8, 9, 13, 14 |
| **E2E** | Full `qai` CLI invocation as a subprocess (or Typer's `CliRunner`), `.feature` fixtures on disk, provider calls mocked at the adapter boundary (never real network/real credentials), asserting on stdout/stderr/exit-code/written report files | 1 per P1 user story (Story 1, Story 4) smoke on every PR; broader story/AC coverage (Story 2, 3, 5) nightly/full run | pytest + `typer.testing.CliRunner` or subprocess invocation of the installed console script | Tasks 1, 3, 7, 8, 9, 10, 12, 13, 14, 15 (full pipeline) |
| **Non-functional** | Security (secret-leak across 4 sinks, HTML injection-inert, secret-scan-clean fixtures), accessibility (color-independence, screen-reader-plaintext, WCAG-AA on the HTML file), performance (plan.md §4 concrete numbers), reliability (failure isolation) | Mandatory security negative tests below are P1/blocking; perf/a11y targets verified where testable without specialized tooling (no axe-core/lighthouse mandated — manual WCAG checklist + automated color-strip assertion sufficient for v1) | pytest (security/perf assertions); manual WCAG checklist for HTML (SDET/QA); no real provider credentials anywhere in the suite | All — see §3 risk-based view |

**Provider SDK calls and the MCP session MUST be mockable and MUST be mocked in unit/integration/E2E tests.** No test in this suite may require real provider credentials or perform real network calls to a provider or a real MCP server. This is enforced by the architecture itself (plan.md §3.1: adapter layer is the only layer touching a vendor SDK; `Credentials` is injected, never read from `os.environ` inside test code) — SDET constructs a fake/mock `Credentials` object and a mock `ProviderClient`/MCP `ClientSession` per test. CI must run fully offline; any test requiring network egress is a test-design defect, not an environment gap.

---

## 2. Functional coverage map (story / FR → layer)

| Story | Key FRs | Primary layer(s) | Notes |
|---|---|---|---|
| Story 1 — credential safety | FR-01, FR-02, FR-03, NFR-Security-01 | Unit (`.env` loader, redaction), Integration (auth-failure mocked adapter), E2E (full run with/without `.env`), **Security** (mandatory negative test, §6a) | P1. Drives the mandatory auth-failure-leak negative test. |
| Story 2 — author a scenario | FR-04, FR-04a, FR-04b, FR-04c, FR-05 | Unit (plan-builder invariant, step registration/collision guard), Integration (`qai list` against real `.feature` fixtures: valid, malformed, both-modes, neither-mode, name-collision) | P2 but foundational — blocks Story 3/4 test execution. |
| Story 3 — run one / run all | FR-06, FR-07, FR-08 | Integration (`qai run --scenario`, `qai run`), E2E (Story 3 ACs 1-3) | P2. |
| Story 4 — report incl. MCP visibility | FR-09 through FR-14b | Unit (reporter pure functions, outcome taxonomy), Integration (MCP wrapper, JSON/HTML file write), E2E (Story 4 AC1-AC8 incl. **file:// HTML no-server test**, §6b) | P1. Largest surface; owns the report-sink matrix (§4). |
| Story 5 — providers I've configured | FR-15, FR-16, FR-17, FR-18, FR-18a, FR-18b, FR-19 | Unit (precedence resolution function — pure, exhaustive matrix), Integration (mocked multi-provider run), E2E (Story 5 AC1-AC3) | P3. Precedence logic is pure and unit-testable exhaustively; see TC matrix in test-cases.md. |

---

## 3. Risk-based prioritization

If time is short, test in this order (ties to user-story priority + security/safety severity, not document order):

1. **P0 — Security negative tests** (§6a/§6b below): credential-leak-on-auth-failure across all 4 sinks; HTML-injection-inert; `.env.example`/fixtures secret-scan-clean. These are explicit mandatory SDET obligations from security-review.md v0.2 (F-02, F-03, F-01 coverage requirement) and block Gate 4 regardless of story priority.
2. **P1 — Story 1 (credential safety)** and **Story 4 (report + MCP visibility)**: these are the two P1 stories; Story 4 is also the largest functional surface (outcome taxonomy, tool-call trace, 3 report sinks).
3. **P1-adjacent — outcome taxonomy correctness** (PASS/FAIL/ERROR/SKIPPED, FAIL≠ERROR, missing-credential⇒SKIPPED not crash, zero-providers⇒FR-17 pre-flight): underpins both Story 1 and Story 4's report correctness; a defect here corrupts every other result.
4. **P2 — Story 2 (authoring) and Story 3 (run one/all)**: foundational to exercising Story 1/4 at all, but lower direct business priority per spec.md.
5. **P3 — Story 5 (provider eligibility/precedence)**: precedence logic is pure and cheap to test exhaustively at the unit layer even though the story itself is P3 — front-load the unit matrix, defer broader E2E coverage if time-constrained.
6. **NFR verification** (color-independence, non-TTY progress, failure isolation, perf numbers): scheduled alongside their owning story's tests, not as a separate late pass, since most are cross-cutting (e.g., color-independence touches every report-producing test).

---

## 4. Report sinks coverage (terminal / JSON / HTML)

All three sinks (NFR-Reporting-01, FR-14a, FR-14b) must independently demonstrate the same per-(test case, model) detail and overall summary content (Story 4 AC1, AC4, AC7) from a single shared `ResultSet` fixture, so sink-parity is itself a tested property, not assumed.

| Sink | Default? | Test approach |
|---|---|---|
| Terminal (rich) | Yes, always shown | Unit: pure render function given a `ResultSet` → assert text content present (outcome labels, tool-call detail, summary totals); color-stripped variant (§5). |
| JSON file (`--json`) | Opt-in, additive | Integration: write to `tmp_path`, re-read, assert schema/content parity with terminal detail; write-failure (unwritable path) → named error, non-zero exit, not a silent "terminal only" fallback (ux §3 C6/C7). |
| Static HTML file (`--html`) | Opt-in, additive | Integration: write to `tmp_path`; E2E: **open the written file via a `file://` URL with no server process and no network interface enabled, assert the full report (per-cell detail, MCP tool-call detail, summary) renders from that one file alone** — this is the mandatory Story 4 AC8 boundary test (§6b) that keeps this feature's scope verifiably distinct from backlog feature `003-hosted-report-viewer` at the test level, not just in spec prose. |

---

## 5. Outcome taxonomy & assertion-vocabulary coverage

- **Outcome enum**: `PASS | FAIL | ERROR | SKIPPED` (plan.md §3.2/§3.3). Test matrix must assert all six pairwise distinctions are visually/structurally different in every sink:
  - PASS vs FAIL (assertion evaluated, met vs not met)
  - FAIL vs ERROR (ran-but-assertion-failed vs did-not-run-due-to-error — Story 4 AC5, the BA's named defect class to avoid)
  - ERROR vs SKIPPED (provider/MCP failure vs missing-credential)
  - missing-credential ⇒ SKIPPED, never a crash (FR-03, Story 1 AC2)
  - zero providers configured ⇒ FR-17 pre-flight short-circuit BEFORE any model call attempted (Story 5 AC3) — distinguished from a per-call SKIPPED
  - one cell ERROR ⇒ siblings still complete and are reported (NFR-Reliability-01 failure isolation, §6c)
- **Assertion vocabulary** (FR-04c, three categories): text-contains/regex, JSON-schema match, tool-call assertion (incl. negative "no tool called" form). Each category needs: 1 pass case, 1 fail case, and the report must show *which* assertion category was evaluated (Story 4 AC6) so a text-match failure is distinguishable from a schema-mismatch failure from a wrong/missing-tool-call failure.
- **MCP tool-call trace** (FR-10/11/12): `ToolCapture` enum `RECORDED | NONE_INVOKED | NOT_APPLICABLE` (plan.md §3.3) — three-way distinction is itself a tested property, not just RECORDED vs not:
  - `RECORDED` — one or more tools invoked; name always shown; args/result shown when `args_available`/`result_available` flags are true, and the report must say so explicitly when false (never imply "no args" when it means "not captured").
  - `NONE_INVOKED` — zero tools invoked during a call that *could* have invoked tools; report shows "no tools invoked" explicitly (Story 4 AC2) — never an omitted section.
  - `NOT_APPLICABLE` — tool-call data does not apply/was not recorded (e.g., call errored before any tool phase) — must be visually distinct from `NONE_INVOKED` per FR-11 ("never left guessing whether tool-call data exists").

---

## 6. Mandatory negative / non-functional tests

### 6a. Security negative tests (from security-review.md v0.2 — mandatory SDET obligations, P0)

These three are explicitly named as required negative tests in security-review.md §5 Action item 3 ("[QA/SDET] Required negative tests"). QA specifies them as cases here; SDET implements them at Gate 3. All are P0/blocking for Gate 4.

1. **Auth-failure key-leak test (F-02, NFR-Security-01 clause b, Story 1 AC4).** Deliberately trigger a provider authentication failure (mocked adapter raises an auth error carrying a fake key-shaped string in its raw exception, simulating what a real SDK exception might contain) and assert the fake key fragment appears in **NONE** of: terminal stdout, the JSON report file, the HTML report file, OR stderr/log output. All four sinks must be asserted in the same test, not as four separate tests that could individually pass while a fifth untested sink leaks.
2. **Malicious-payload HTML-inert test (F-03).** A scenario's mocked model response and/or MCP tool-call arguments/result contain `<script>alert(1)</script>` and `<img src=x onerror=alert(1)>` payloads. Render the HTML report and assert: (a) the payload text appears in the HTML source only as escaped entities (`&lt;script&gt;`), never as live markup; (b) the generated HTML file contains **zero** `http://`/`https://` external asset references (no `<link>`, `<script src=`, font/CDN URL) — folding in F-08's self-containment check; (c) (best-effort, parsing-based, not a live browser) the HTML contains no executable `<script>` tag sourced from untrusted content.
3. **Secret-scan-clean fixture test (F-01 coverage requirement).** `.env.example` and every committed test fixture (`.feature` files, prompt-template files, JSON-schema files, any committed sample JSON/HTML report fixtures) pass the secret scan (betterleaks per state.md Tooling notes). `.env.example` MUST contain placeholder values only (e.g. `OPENAI_API_KEY=`), never a real-looking key-shaped string. This is a CI-gate assertion (devops wires the scanner per security-review F-01) but QA specifies the fixture-content requirement here so SDET's fixtures are authored scanner-clean from day one, not retrofitted.

### 6b. File:// HTML no-server test (Story 4 AC8 — REQUIRED boundary test)

Given a completed evaluation's `ResultSet` and a written HTML report file, open it via a `file://` local path **with no HTTP server process running and no network interface required/used**, and assert the full report — per-(test case, model) detail, MCP tool-call detail (including the three-way `ToolCapture` distinction), and overall summary — renders using only that one file. This is the literal acceptance check for Story 4 AC8 and security-review F-08, and is the test-level boundary that keeps this feature distinct from backlog `003-hosted-report-viewer` — verifiable by a test, not only asserted in spec prose. SDET may implement the "renders" assertion via static HTML parse/structure assertions (no live browser required, since the report explicitly requires no JS to be perceivable per ux-spec §5) and/or a headless-browser open with networking disabled as a stronger variant; either satisfies this plan's intent as long as no server process is started and no live network call occurs during the assertion.

### 6c. Reliability / failure isolation (NFR-Reliability-01)

One (scenario × model) cell raises an unhandled exception from the mocked adapter (e.g., simulated timeout) — assert: (1) the cell is recorded as `ERROR`, not silently dropped; (2) all sibling cells in the same run still execute and are reported; (3) the overall run does not crash (`qai run` exits with its normal completion exit code, not an uncaught-traceback crash).

### 6d. Non-TTY progress (plan.md §3.7/§4)

Invoke the run with stdout/stderr piped (non-TTY) and assert **≥ 1 plain stderr status line per (scenario × model) cell state transition**, with no ANSI escape codes and no in-place-redraw reliance, satisfying plan.md §4's concrete target.

### 6e. Color-independence (ux §5, plan §4 "literal acceptance check")

For a `ResultSet` containing at least one of each outcome (PASS/FAIL/ERROR/SKIPPED), render the terminal report with `NO_COLOR=1` (and separately, piped/non-TTY) and assert every outcome is still distinguishable via a text label/glyph alone (e.g., literal strings "PASS"/"FAIL"/"ERROR"/"SKIPPED" present), with ANSI codes stripped from the captured output before the assertion.

---

## 7. Cross-platform sensitivity (C1)

DevOps owns the CI matrix (macOS/Linux/Windows) and `ci-strategy.md`; QA flags here which test-case categories are platform-sensitive so devops can ensure matrix coverage actually exercises them, not just run the full suite redundantly on three OSes:

- **Path handling** (`.feature` file discovery, `--json`/`--html` output paths, default `./qai-report-<timestamp>.{json,html}` naming, F-04's path-sanitization developer ASK) — Windows path-separator and reserved-filename behavior differs from POSIX; TC cases touching file discovery/output paths should run on all three OSes, not just Linux CI.
- **`NO_COLOR` / non-TTY detection** — terminal capability detection (`Console.is_terminal`) can behave differently across OS terminal emulators/CI runners; the non-TTY progress test (§6d) and color-independence test (§6e) should be matrix-covered.
- **`file://` URL construction for the HTML-no-server test (§6b)** — `file://` URL syntax differs between Windows (`file:///C:/...`) and POSIX (`file:///home/...`); the boundary test must construct the URL platform-correctly, not assume POSIX form.
- Provider-adapter/MCP-mock logic itself, the assertion vocabulary, and the outcome taxonomy are pure Python with no OS-sensitive behavior — single-OS (Linux CI) execution is sufficient for those; QA does not ask devops to triple-run the full unit suite for cost reasons, only the three categories above.

---

## 8. Entry & exit criteria

- **Entry**: spec.md v0.5 approved (Gate 1), ux-spec.md v0.2 approved (Gate 1), plan.md v1.1 approved (Gate 2), security-review.md v0.2 approved (Gate 2). All four are met as of this plan's authoring.
- **Exit (Gate 3 readiness)**: test-plan.md and test-cases.md delivered and internally consistent with plan.md §7's 15-task breakdown; the 3 mandatory security negative tests (§6a) and the file:// HTML no-server test (§6b) are specified as cases (test-cases.md TC-SEC-01..03, TC-065); step-phrase-wording and Ollama open items are explicitly handled as wording-independent / conditional (§9 below) so SDET is not blocked from building. **This plan is the QA sign-off gate — without it, Gate 3 cannot open** (CONVENTIONS §8).
- **Exit (feature done, post-Gate-3/4)**: all P1 stories (Story 1, Story 4) green at unit + integration + E2E; P0 security negative tests green; betterleaks scan clean (security-review F-01, devops-owned gate); no open P0/P1 defects; color-independence, non-TTY progress, and failure-isolation NFR tests green.

---

## 9. Test environments & data

- **Environment**: fully offline. No test in this suite contacts a real provider API or a real MCP server. The architecture's injected `Credentials` object and abstract `ProviderClient`/MCP `ClientSession` interfaces (plan.md §3.1) are the mock seam; SDET constructs fakes/mocks at these boundaries for unit, integration, and E2E layers alike.
- **Fixture credentials**: test `Credentials` objects use obviously-fake values (e.g. `sk-test-fake-not-a-real-key-0000`) — never real-shaped secrets, and these fixture files must themselves pass the secret scanner (§6a item 3) since "obviously fake" to a human is not the same guarantee as "not flagged by a pattern-matching scanner"; SDET should consult security-review.md's scanner-coverage requirement when authoring these.
- **`.feature` fixtures**: a fixture library covering — one scenario/file (happy path), malformed Gherkin (parse-error case), two same-named scenarios across two files (collision case), both-prompt-modes-present and neither-mode-present (FR-04b ambiguity cases), each of the three assertion-vocabulary categories (pass + fail variant each), zero/one/multiple FR-18a targeting steps per scenario, tagged scenarios (deferred per Q2 — see §9.2 below, kept as a stub fixture only).
- **Mocked provider/MCP doubles**: one mock per supported adapter (OpenAI, Anthropic, Google/Gemini — plan.md §3.4a firm set) returning canned responses, including a tool-call-bearing response and a non-tool-call response, and an MCP `ClientSession` double recording `call_tool` invocations with controllable `args_available`/`result_available` flags to exercise the SHOULD-detail paths.
- **Time/clock**: report default filenames embed a UTC timestamp (plan.md §3.8) — tests needing deterministic filenames should inject/freeze the clock rather than parsing a wildcard, to keep assertions exact.

### 9.1 Step-phrase wording — handled as wording-independent (BA+QA co-owned ratification still pending)

spec.md §9.1/§9.2/§9.4 and plan.md §3.6/§8 item 1 establish that the **requirement** (prompt-source modes are distinct, whole-line steps; both/neither rejected; the three vocabularies — prompt-source, assertion, targeting — never collide) is locked, but the **concrete step-phrase wording** is not yet ratified — that is a BA+QA pass still pending, which this plan does not block on and does not pre-empt. Per plan.md §3.6, behave's anchored `parse`-expression whole-line matching plus its `AmbiguousStep` registration-time guard make collision structurally impossible for *any* wording that keeps the three vocabularies lexically distinct — so test-cases.md's ambiguity/collision cases (TC-011 through TC-014, TC-031) are written against:

- the **requirement** (exactly-one prompt source; both/neither rejected with a clear error naming scenario+file+offending step; the three vocabularies are separately-registered and a build-time `AmbiguousStep` guard fails CI on overlap), and
- the **candidate sketches already in spec.md §9.1/§9.2/§9.4** for concrete worked examples in the test data (e.g. `Given the prompt is:` / `Given the prompt template is "<path>"` / `Given the model under test is "<provider:model>"`), explicitly flagged as **illustrative wording, not the final ratified vocabulary**.

When the BA+QA Gate-1 step-phrase ratification pass lands final wording, test-cases.md's fixture text is updated to match (a fixture-data edit, not a strategy change) — this plan's case *intent* does not change. QA will perform that ratification pass alongside the BA per spec.md §9's co-ownership; it is tracked as open cross-agent coordination, not a gap in this plan.

### 9.2 Ollama / FR-15 non-credential-availability nuance — conditional/deferred test cases

plan.md §3.4a and §8 item 5 flag that Ollama's local-reachability-gated eligibility model does not literally fit FR-15's "credential presence governs eligibility" wording, and this is an **open BA decision** (not yet resolved) on whether FR-15's wording is extended to admit a non-credential availability path. Per plan.md, Ollama is **tentative/optional** and out of the firm v1 adapter set (OpenAI, Anthropic, Google/Gemini are firm). Consequently:

- This plan does **not** include Ollama in the firm provider-eligibility test matrix (test-cases.md's FR-15/FR-18 precedence cases use the three firm providers only).
- Test-cases.md includes one **explicitly deferred/conditional** case (TC-052) stubbing Ollama's reachability-gated eligibility behavior, marked "do not implement until the BA resolves the FR-15 wording question (plan.md §8 item 5); if resolved no/Ollama dropped, delete this case; if resolved yes, promote it to the firm matrix using the same precedence-test pattern as the credentialed providers." This keeps the test suite from being blocked by, or silently ignoring, the open item.
- **Decision needed**: this is a BA-owned open item already logged in plan.md §8 item 5 and carried forward in state.md Gate 2 approval notes — QA is not raising a new gap, only confirming test-design treatment of an already-flagged one.

---

## 10. Defect handling

- **Severity**: P0 = security negative test failure, secret leak, or HTML live-script execution (blocks all merges); P1 = P1-story functional failure, outcome-taxonomy conflation (FAIL/ERROR/SKIPPED), failure-isolation violation (one cell crashes the run); P2 = P2/P3-story functional failure, NFR target miss (perf number, non-TTY line count) that doesn't break correctness; P3 = cosmetic/report-formatting nit.
- **Escalation**: a P0/P1 defect found during SDET's Gate-3 test-writing or developer's TDD cycle is raised to the coordinator immediately, not batched; QA re-validates the fix against the original test case, not just "tests are green."
- **Triage**: developer owns the fix; QA owns confirming the test case's intent was met (not just that some test now passes); architect is looped in if the fix requires a design change (e.g., a step-phrase collision surfaces post-ratification — see §9.1's `AmbiguousStep` CI guard, which exists precisely to catch this class early).

---

## Gate-3-readiness sign-off

I (qa-engineer) sign off this test strategy as ready for Gate 3. It is built directly against plan.md v1.1's 15-task TDD breakdown (§7) and security-review.md v0.2's mandatory negative-test obligations. The SDET may begin writing failing tests against `test-cases.md` v0.1. Two items remain explicitly open and are handled as **non-blocking** per §9.1/§9.2 above: (1) final step-phrase wording (BA+QA pass, wording-independent case design already in place); (2) the Ollama/FR-15 BA decision (conditional case stubbed, not in the firm matrix). Neither blocks SDET from starting.
