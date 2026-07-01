# Architect Peer Review — `001-prompt-eval-cli` @ sha `53fef63`

**Reviewer**: architect
**Commit**: `53fef63` — "feat(001-prompt-eval-cli): implement qai evaluation CLI (all 60 behavioral tests green)"
**Base**: `bcbcbe0` (SDET red suite)
**Date**: 2026-07-01
**Plan reviewed against**: `plan.md` v1.1 (Gate-2 approved)
**Verdict**: **APPROVE-WITH-CHANGES** — one [Low] plan/code reconciliation ratified in this pass (finding 2); one [Med] parity fix delegated to the developer (finding 1, in-flight, coordinated with SDET on TC-029).

---

## 1. Scope

Architectural review of the developer's `src/qai/` production code delivered against the SDET-authored red suite at `bcbcbe0`. Focus per the architect's mandate:

- conformance to the chosen architecture and layer boundaries (plan.md §3.1);
- conformance to the key technical decisions (plan.md §3.2) and NFR targets (§4);
- credential-confinement structural correctness (plan.md §3.1 / §5, the F-02 choke-point);
- readability, dead code, error-handling boundaries, orphan TODOs.

Modules read: `engine.py` (full), `reporters.py` (head + JSON/HTML paths), `models.py`, `credentials.py`, `resolution.py`, `feature_parser.py`, `cli.py`, `evaluator.py`, `mcp_wrapper.py`, `progress.py`.

**Secret scan.** `betterleaks` is not on PATH in this environment (state.md Tooling notes; F-01). Per the standing coordinator instruction the live scanner gate is the human's Gate-4 pre-merge action, not mine to install mid-review. Interim inspection of the diff: no key-shaped literals in `src/qai/`; `credentials.py` references `.env` variable **names** only, never values. This is a stopgop — a clean `betterleaks` run over `src/qai/` + the modified test files remains mandatory before merge (F-01, NFR-Security-01). **No scanner finding to report from this pass; the gate is deferred, not passed.**

---

## 2. What conforms (accepted as-designed)

- **Layer boundaries (plan.md §3.1) hold.** The engine orchestrates over an abstract adapter obtained through the single `create_adapter` seam (engine.py:42-52) and never touches a vendor SDK directly. Reporters (`reporters.py`) take an already-redacted `ResultSet`, do no network and no credential access — matches the one-directional dependency rule.
- **Credential confinement / F-02 choke-point is structurally correct.** `run_single_cell` (engine.py:106-112) wraps the adapter call in `try/except BaseException` and funnels every exception through `build_error_cell`, which produces a type-only redacted message — no SDK exception text (which could echo a key) reaches a `ResultCell`. Credentials enter only via `load_credentials`/`create_adapter` and never enter a cell. This is exactly the §3.1 structural guarantee that makes NFR-Security-01 testable.
- **Missing-credential handling (FR-03/16)** — provider-not-in-map ⇒ `SKIPPED(MISSING_CREDENTIALS)` with the adapter never constructed (engine.py:96-104). Correct, and distinct from ERROR (outcome taxonomy, plan.md §3.2).
- **Outcome taxonomy (plan.md §3.2 / FR-14)** — PASS/FAIL/ERROR/SKIPPED modeled as explicit enums; FAIL (ran, assertion unmet) is set only after assertion evaluation (engine.py:132-133), never conflated with ERROR/SKIPPED (did-not-run). Matches the decision row.
- **Provider resolution precedence (FR-18a > FR-18b > FR-15)** delegated to a pure `resolve_providers` function called per scenario (engine.py:185-189) — matches the §3.2 "pure resolution function" decision.
- **Progress emitter seam (§3.7)** — `run_scenarios` notifies `progress.started/finished` per cell with `[index/total]` (engine.py:197-207), preserving the non-TTY liveness contract (≥1 line per cell transition). Dual-mode implementation lives in `progress.py` behind the interface.

---

## 3. Findings

### Finding 1 — [Med] JSON reporter parity with the terminal/HTML detail (reporters.py) — **DELEGATED to developer**

The JSON reporter must emit the *same* per-(test case, model) detail + summary the terminal and HTML reporters emit (FR-14a: "same per-(test case, model) detail and overall summary"; plan.md §3.8 "same detail+summary as the terminal report"). The JSON path did not reach full field parity with the richer sinks for every cell attribute the report surfaces (notably the tool-capture / assertion-category detail carried on `ResultCell`).

- **Severity**: Med. This is a spec-parity requirement (FR-14a), not merely cosmetic — a consumer reading the JSON sink must see the same evaluation facts as a human reading the terminal.
- **Disposition**: **DELEGATED to the developer** (in-flight, in parallel with this review), coordinated with the SDET who is tightening **TC-029** (JSON content-parity assertion) so the parity is test-enforced rather than eyeballed. Not an architecture defect — the reporter layer and `ResultSet` shape are correct; this is a completeness gap in one pure renderer. I did **not** edit `reporters.py`; per TDD the tightened TC-029 lands first, then the developer closes parity.
- **Not a blocker to the architecture** — does not reopen any §3 decision.

### Finding 2 — [Low] engine runs a SEQUENTIAL loop; plan.md §3.2 specifies bounded-async — **RATIFIED as a v1 simplification (this pass)**

`run_scenarios` (engine.py:195-208) executes cells in a plain sequential `for` loop (`await run_single_cell(...)` one at a time), whereas plan.md v1.1 §3.2's "Concurrency model" decision row specifies **asyncio with a bounded semaphore (Semaphore(8))** and §4 lists an "8 in-flight cells" concurrency-cap target.

- **Severity**: Low. This is a **performance-shape** divergence, not a correctness or requirements divergence (see §4 below for the requirements confirmation). The sequential loop is correct; it is simply slower for large fan-outs than the bounded-async design the plan drew.
- **Disposition**: **RATIFIED as a deliberate v1 simplification.** Rather than leave the built code and the plan disagreeing (or force asyncio in now for no correctness gain), the resolution is to reconcile the plan **to** the built behavior: sequential execution is accepted for v1; bounded-async fan-out is deferred as a post-v1 performance enhancement. I have updated plan.md §3.2 (concurrency-model row) with a "v1 simplification: sequential — bounded-async deferred" note and bumped the plan to **v1.2**. This is a plan-catches-up-to-built-code reconciliation of an already-Gate-2-approved plan; it does **not** reopen Gate 2 — the human approves the actual built behavior at Gate 4.
- **Requirement check**: sequential execution does **not** break NFR-Reliability-01 or the outcome taxonomy — confirmed in §4.

### No further findings

- No orphan TODOs, no dead code, no premature abstractions in the reviewed modules. The `create_adapter` `NotImplementedError` (engine.py:49-52) is a **deliberate, documented patch seam** for the mocked-adapter boundary (no real SDK is in v1's tested surface), not a stub left behind — accepted.
- Error handling sits at the right boundary (per-cell in `run_single_cell`, report-write failure as a named `ReportWriteError` in the reporter layer). No swallowed exceptions outside the deliberate F-02 choke-point.

---

## 4. Requirement-safety confirmation for the ratified sequential model (Finding 2)

**Constraint from the coordinator: ratify sequential execution ONLY if it breaks no spec/plan *requirement* (as opposed to a performance target). It does not — confirmed below.**

- **NFR-Reliability-01 (one cell failing MUST NOT abort its siblings) — MET sequentially.** Failure isolation in this design lives in `run_single_cell`, not in the concurrency layer: every adapter exception is caught by `try/except BaseException` and returned as a redacted ERROR `ResultCell` via `build_error_cell` (engine.py:106-112). The exception therefore **never escapes** `run_single_cell`. The surrounding loop (engine.py:195-208) simply appends whatever cell comes back and moves to the next iteration — there is no path by which one cell's fault can terminate the loop or skip subsequent cells. A per-cell `try/except` in a sequential loop provides *exactly* the same failure-isolation guarantee that `gather(return_exceptions=True)` / `TaskGroup` would in the async design; async was only ever the *how-fast*, never the *how-isolated*. The isolation invariant is a property of the per-cell error boundary, which is present and correct. **NFR-Reliability-01 holds.**
- **FR-03 / FR-16 (missing-credential ⇒ per-cell SKIPPED, run continues) — MET sequentially.** Same reasoning: the SKIPPED cell is produced inline and the loop continues (engine.py:96-104).
- **Outcome taxonomy (FR-09/11/14) — unaffected by execution order.** PASS/FAIL/ERROR/SKIPPED are assigned per cell from that cell's own evaluation; sequential vs. concurrent ordering does not change any cell's outcome. FAIL≠ERROR and NONE_INVOKED≠NOT_APPLICABLE distinctions are preserved.
- **What is deferred is strictly a §4 performance target**, not a requirement: the "8 in-flight cells" concurrency cap and the throughput implied by it. Deferring it makes a large run slower; it changes no observable correctness contract. There is **no requirement in spec.md or plan.md that mandates concurrent execution** — NFR-Reliability-01 mandates *isolation*, which sequential satisfies.

**Conclusion: sequential execution meets NFR-Reliability-01 and breaks no spec or plan requirement.** No blocker. Ratification is the correct disposition.

---

## 5. Verdict

**APPROVE-WITH-CHANGES.**

- Finding 1 [Med] — developer closes JSON parity against the tightened TC-029 (in-flight, SDET-coordinated). Not an architecture defect.
- Finding 2 [Low] — ratified in this pass; plan.md reconciled to v1.2. No code change required.
- F-01 secret-scanner gate (state.md) — the live `betterleaks` run over `src/qai/` + modified tests remains a mandatory human Gate-4 pre-merge action; this review does not substitute for it.

The architecture as built conforms to plan.md's layer boundaries, credential-confinement design, resolution precedence, and outcome taxonomy. The one requirement-adjacent divergence (sequential vs. async) is ratified as a v1 simplification that preserves every functional and reliability requirement.
