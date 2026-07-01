# Technical Plan: Prompt Evaluation CLI (qai-evaluator)

**Feature ID**: `001-prompt-eval-cli`
**Owner**: architect
**Version**: 1.2 (sequential-execution ratification — §3.2 concurrency-model reconciled to built code @ sha 53fef63)
**Status**: in-review
**Spec**: `specs/001-prompt-eval-cli/spec.md` (v0.5)
**UX spec**: `specs/001-prompt-eval-cli/ux-spec.md` (v0.2)

> Technical, not functional. Every choice below cites the FR/NFR it serves. Binding constraints **C1 (platform-agnostic, macOS/Linux/Windows)** and **C2 (runtime MUST NOT be Node.js/JavaScript — firm human exclusion)** are honored throughout.

---

## 1. Summary

**Primary requirement**: a cross-OS, non-Node CLI that runs prompt-evaluation test cases authored as Gherkin `.feature` files against the LLM providers the user has credentialed in `.env`, and produces a terminal report (default) plus optional JSON and self-contained static-HTML report files — uniquely surfacing, per model call, the MCP tool calls that occurred (FR-10/FR-11/FR-12).

**Chosen approach**: a **Python 3.11+** CLI. Python is the only mature, cross-platform, non-Node runtime present on the target machine (probe in §2) and has a first-class, actively-maintained Gherkin/BDD engine — **behave** — that satisfies C2's "Cucumber/Gherkin implementation in the chosen language" requirement without any JavaScript. The CLI is a thin orchestrator: `behave` parses and selects scenarios (FR-04/06/07/08); custom step definitions translate Gherkin steps into an internal *evaluation plan* (prompt source, provider/model targeting, assertions); an async provider-call layer executes each (scenario × model) cell, capturing token usage and the MCP tool-call trace; a results aggregator renders three report sinks (terminal via **rich**, JSON via stdlib `json`, HTML via **Jinja2** into one inlined file). No server, no database — a stateless run→report pipeline (§3.3).

---

## 2. Current stack analysis

Greenfield repo: only `README.md`, `.gitignore`, and `specs/**` are tracked. No build system, no manifest, no source yet. `.gitignore` already excludes `.env` / `.env.*` (keeps `!.env.example`) — this directly supports FR-01/NFR-Security-01 and is retained.

**Toolchain probe (this machine, 2026-06-30):**

| Runtime | Present | Verdict for C2 / C1 |
|---|---|---|
| Python 3.14.2 (`/usr/local/bin/python3`; `venv` + `tomllib` in stdlib) | ✅ | **Chosen.** Non-Node (C2 ✅), cross-OS (C1 ✅), mature BDD ecosystem. |
| Go | ❌ not on PATH | Would satisfy C1/C2 but absent; adding a toolchain is friction with no offsetting benefit here. |
| Rust | ❌ | Same as Go; steeper for a glue-heavy CLI. |
| Java / .NET | ❌ | Absent. |
| Ruby 2.6.10 | ⚠️ present but stale/EOL | Cucumber-Ruby exists but 2.6 is end-of-life; rejected on maintenance risk. |
| Node 20 | present | **Excluded by C2** (firm human exclusion). |

**Proposed stack + rationale (greenfield):**

| Layer | Choice | Why (FR/constraint) |
|---|---|---|
| Runtime | Python **3.11+** (dev/CI pin; 3.11 floor for `tomllib`, `ExceptionGroup`, `asyncio.TaskGroup`) | C1, C2. Only present mature non-Node runtime. |
| BDD / Gherkin engine | **behave** (`behave>=1.2.6`) | FR-04, FR-04a/b/c, FR-06, FR-07, FR-08, FR-18a — C2-compliant pure-Python Cucumber-family engine; see §3.6 for feasibility proof of the parsing-sensitive items. |
| CLI framework | **Typer** (`typer>=0.12`) on Click | FR-06/07 (`run`), FR-18b (`--provider` flag), C2 (`qai list`); first-class `--help`, non-interactive, composes flags cleanly (NFR-Usability-02). |
| Terminal rendering | **rich** (`rich>=13`) with NO_COLOR / non-TTY awareness | NFR-Reporting-01, ux §4/§5 — see §3.7 for the non-TTY progress fork. |
| HTML templating | **Jinja2** (`jinja2>=3.1`) | FR-14b — single self-contained file (§3.8). |
| Provider SDKs | Explicit supported set (each is a `ProviderClient` adapter): **OpenAI** (`openai>=1.x`), **Anthropic** (`anthropic>=0.34`), **Google / Gemini** (`google-genai>=0.3`). **GitHub Copilot** — named but **NOT a viable standard adapter** (no general third-party completions API; see §3.4a). **Ollama** — **TENTATIVE / OPTIONAL** (local, no credential; availability via reachability check, not `.env`; see §3.4a + §8 feedback). | FR-15, FR-18 — each *credentialed* provider gated on its `.env` credential; Ollama gated on local-endpoint reachability instead (the non-credential nuance flagged to BA, §8). |
| MCP integration | **`mcp` Python SDK** (`mcp>=1.0`) as the tool-call transport/observer | FR-10/11/12 (§3.5). |
| Assertions | stdlib `re` (text/regex) + **jsonschema** (`jsonschema>=4`) + internal tool-call matcher | FR-04c (three assertion categories). |
| Config (run-level defaults, optional) | stdlib `tomllib` (read-only) | FR-18b floor / ux Option D fallback (not primary). |
| Packaging | `pyproject.toml` (PEP 621), `qai` console-script entry point; **pipx**-installable | C1 cross-OS install; `python -m qai` always works as fallback. |
| Test framework | **pytest** (unit/integration) + `behave` self-tests for step definitions | CONVENTIONS §6/§8; final framework choice is the SDET's per §10, but Python-native is implied by this stack. |

License note for §3.5: behave (BSD), Typer/Click (BSD/MIT), rich (MIT), Jinja2 (BSD), jsonschema (MIT), openai/anthropic SDKs (Apache-2.0 / MIT), `mcp` SDK (MIT) — all permissive, no copyleft. None is a fork of or dependency on `/Users/karinapedroza/promptfoo` (studied read-only only; no code copied — Reference material rule honored).

---

## 3. Proposed solution

### 3.1 Architecture

```
                          qai (Typer CLI entrypoint)
                                   │
            ┌──────────────────────┼───────────────────────────┐
            │                      │                            │
        qai list                qai run [--scenario]        (--json / --html
       (discover+validate)      [--provider ...]             output flags)
            │                      │
            ▼                      ▼
   ┌─────────────────┐   ┌──────────────────────────────────────────┐
   │  Discovery /    │   │            Evaluation engine               │
   │  Validation     │   │                                            │
   │  (behave parse) │   │  1. behave parses *.feature                │
   │  FR-04,05,04b   │   │     selects scenarios (name/tag) FR-06/07/8│
   └─────────────────┘   │  2. step defs build EvaluationPlan         │
                         │     - prompt source  (FR-04a/b)            │
                         │     - model targeting (FR-18a) ── merge ─┐ │
                         │     - assertions      (FR-04c)           │ │
                         │  3. provider/model resolution            │ │
                         │     FR-18a > --provider(FR-18b) > FR-15  │ │
                         │     credential gate (FR-01/03/16/17) ────┘ │
                         │  4. async fan-out: per (scenario × model)  │
                         │       ProviderClient.call()                │
                         │         └─ MCP session → tool-call trace   │
                         │            FR-10/11/12                     │
                         │  5. assertion eval → ResultCell            │
                         │       FR-09/13/14 outcome taxonomy         │
                         └───────────────────┬────────────────────────┘
                                             ▼
                              ResultSet (in-memory, ephemeral)
                                             │
                 ┌───────────────────────────┼───────────────────────────┐
                 ▼                           ▼                           ▼
        TerminalReporter (rich)      JsonReporter (stdlib)      HtmlReporter (Jinja2)
        default, always shown        --json <path> (FR-14a)     --html <path> (FR-14b)
        NFR-Reporting-01             same detail+summary        single inlined file://
```

**Boundaries / layering (one-directional dependencies):**

- **CLI layer** (Typer) — argument parsing only; no provider or I/O logic. Translates flags into an `EvalConfig` and calls the engine.
- **Engine layer** — pure orchestration over an abstract `ProviderClient` interface; knows nothing about a specific vendor SDK or about terminal rendering. Emits a typed `ResultSet`.
- **Provider adapter layer** — one adapter per provider implementing `ProviderClient`; the *only* layer that touches a vendor SDK, reads a credential (from an injected `Credentials` object, never `os.environ` directly — testability + FR-02), and owns the MCP session for that call.
- **Reporter layer** — three pure functions `ResultSet → sink`; no network, no credential access. The HTML/JSON reporters MUST receive an already-redacted `ResultSet` (no credential ever enters a `ResultCell` — enforced at the engine boundary, FR-02).

This separation is what makes NFR-Security-01 testable: only the adapter layer can see a key, and it is structurally prevented from putting one into a `ResultCell`, so the reporters (the only things that produce human-visible output) physically cannot leak one.

### 3.2 Key technical decisions

| Decision | Options considered | Chosen | Rationale | Spec FR |
|---|---|---|---|---|
| Runtime | Python, Go, Rust, Ruby, (Node ✗ by C2) | **Python 3.11+** | Only mature non-Node runtime present (§2); richest Gherkin + LLM-SDK ecosystem; cross-OS. | C1, C2 |
| Gherkin/BDD engine | behave, pytest-bdd, radish, Cucumber-Ruby | **behave** | Pure-Python Cucumber-family, standalone runner (own `behave` command we can drive in-process), explicit step-matching we control (§3.6); pytest-bdd couples scenarios to pytest collection, awkward for an end-user authoring `.feature` files outside a test suite. | FR-04, 04a/b/c, 06, 07, 08, 18a |
| Step matching mode | regex steps, **parse/cfparse** expressions | **`parse` expressions, anchored** | Whole-string anchored matching makes "both modes / neither mode" detection and cross-vocabulary collision impossible by construction (§3.6) — the FR-04b/FR-18a feasibility ask. | FR-04b, 18a |
| Prompt-source disambiguation | infer by content, distinct step phrases | **Lexically distinct step keywords**, validated pre-call at `list`/`run` | FR-04b demands the parser detect both-present / neither-present; distinct steps + a per-scenario plan-builder invariant ("exactly one prompt source") gives a deterministic authoring error. | FR-04a, 04b |
| Provider/model targeting | tag, step, flag, env, config | **Step (FR-18a) > flag (FR-18b) > all-configured floor (FR-15)** | Locked by spec §7 Q1b ("C + A combination"); precedence implemented as a pure resolution function. | FR-18, 18a, 18b, 19 |
| Concurrency model | threads, multiprocessing, **asyncio** | **v1: sequential execution (bounded-async deferred)** | **v1 simplification (ratified 2026-07-01, architect, against built code @ sha 53fef63).** The engine runs cells in an `async` context but executes them one at a time (a sequential `await` loop; engine.py:195-208), not the originally-planned `asyncio` + `Semaphore(8)` bounded fan-out. Rationale: v1 is correctness-first; async fan-out is a **post-v1 performance enhancement**, not a correctness feature. Crucially, **failure isolation (NFR-Reliability-01) does not depend on concurrency** — it lives in the per-cell `try/except → build_error_cell` boundary inside `run_single_cell`, so one cell's error still never aborts its siblings under sequential execution (the exception never escapes the cell; the loop continues). The 8-in-flight concurrency cap (§4) is therefore a **deferred performance target**, not an unmet requirement. Bounded-async (the original `asyncio.TaskGroup`/`gather(return_exceptions=True)` design) is retained as the documented post-v1 upgrade path — the per-cell isolation boundary already in place makes that a drop-in swap. | NFR-Reliability-01, FR-03 |
| Failure isolation | fail-fast, **per-cell capture** | **Per-cell try/except → ResultCell(error)** | Each (scenario×model) is an independent task whose exception becomes a typed error outcome, never propagates to abort siblings. | FR-03, 14, 16; NFR-Reliability-01 |
| Outcome taxonomy | bool pass/fail, **5-state enum** | **`PASS / FAIL / ERROR / SKIPPED / NO_TOOLS_NA`** distinctions | FR-14 demands "assertion failed" ≠ "did not run"; FR-11 demands "zero tools" ≠ "not recorded". Modeled as explicit enums so reporters can't conflate them. | FR-09, 11, 14 |
| MCP tool-call capture | parse provider response only, **observe MCP session** | **Wrap the MCP `ClientSession` to record every `call_tool`** (name always; args+result when the transport yields them) | FR-10/12 — name is the MUST floor obtainable from the model's tool-call request; args/result are the SHOULD captured opportunistically (§3.5, resolves feedback item 1 / Q4). | FR-10, 11, 12 |
| Terminal report | print, **rich** | **rich Console with explicit `no_color`/`force_terminal` handling** | NFR-Reporting-01 + ux §5 color-independence; rich natively honors `NO_COLOR` and detects non-TTY. | NFR-Reporting-01 |
| Progress under non-TTY | spinner only, **dual-mode emitter** | **TTY: live status lines; non-TTY: periodic plain `[i/N] scenario × model → outcome` log lines** | ux feedback item 3 — real implementation fork (§3.7). | NFR-Reporting-01, NFR-Reliability-01 (visible liveness) |
| HTML report | external assets, **single inlined file** | **One Jinja2 template, all CSS inlined, zero JS required for content, no network refs** | FR-14b — `file://`-openable, server-less, self-contained; distinct from backlog 003 (§3.8). | FR-14b |
| Persistence | sqlite, json store, **none** | **None** | Stateless run→report; no history/trends/multi-user (all out of scope §6). See §3.3. | — |
| Credential access | read `os.environ` anywhere, **inject `Credentials`** | **Single `.env` loader → immutable `Credentials` object injected into adapters** | FR-01/02 — one choke point; reporters never receive it; never logged. | FR-01, 02, 19 |

### 3.3 Data model changes — **NO PERSISTENCE LAYER. DBA NOT INVOKED.**

This feature needs **no database and no persistent store**, and I have deliberately **not** invoked the dba. Rationale, tied to the spec:

- The CLI is a **stateless run→report pipeline**: one invocation reads `.feature` files + `.env`, executes calls, holds results in memory, renders them, and exits. Nothing must survive between runs.
- Every capability the spec lists is satisfied without durable state: history storage, trend-over-time dashboards, and team/multi-user report sharing are **explicitly out of scope** (spec §6).
- The only things written to disk are **report artifacts the user explicitly asks for** (`--json` / `--html`, FR-14a/14b) — these are output files, not a managed datastore, with no schema-evolution, query, indexing, integrity, or retention concerns that would warrant a DBA.
- Credentials live in `.env` (FR-01), never in a store this feature manages.

If a future feature adds run history or trend comparison (today out of scope), that is the point to invoke the dba — flagged here so the boundary is explicit, not forgotten.

**In-memory domain model (typed dataclasses / `pydantic` optional — not persisted):**

- `EvaluationPlan` — per scenario: `name`, `feature_file`, `prompt_source` (one of Inline | TemplateFile, enforced exactly-one, FR-04b), `targeted_models: list[ModelRef]` (FR-18a; empty ⇒ falls through), `assertions: list[Assertion]` (FR-04c).
- `ModelRef` — `provider: str`, `model: str | None` (e.g. `openai:gpt-5` → provider=`openai`, model=`gpt-5`). Names only, **never a credential** (FR-19).
- `Credentials` — immutable map provider→key, loaded once from `.env`; never serialized, never entered into any `ResultCell`.
- `ToolCall` — `name: str` (always), `arguments: dict | None`, `result: Any | None`, `args_available: bool`, `result_available: bool` (FR-12 SHOULD-detail flags).
- `ResultCell` — `scenario`, `model_ref`, `outcome: Outcome`, `tokens: TokenUsage | None`, `assertion_results: list[AssertionResult]` (each carries its category so the report shows *which* assertion type failed — Story 4 AC6), `tool_calls: list[ToolCall]`, `tool_capture: ToolCapture` (enum: `RECORDED | NONE_INVOKED | NOT_APPLICABLE` — FR-11), `error: ErrorInfo | None` (redacted message, FR-02).
- `Outcome` (enum) — `PASS | FAIL | ERROR | SKIPPED`. (FAIL = ran, assertion unmet; ERROR/SKIPPED = did not run — FR-14.) `SKIPPED` carries a reason (`MISSING_CREDENTIALS`, etc., FR-03/16).
- `ResultSet` — all cells + computed `Summary` (totals by outcome, FR-13).

### 3.4 API / interface changes (CLI surface)

Maps directly onto ux §2's C1–C7. All commands are non-interactive and CI-friendly (ux §2 deep-link requirement); none requires a TTY or an interactive prompt as the sole path.

| Command / flag | Purpose | FR |
|---|---|---|
| `qai list [--path <dir>]` | Discover + validate scenarios; print one row per scenario with file path; surface parse/ambiguity errors **without spending a model call** (ux §4 cheap pre-check). | FR-04, 05, 04b |
| `qai run` | Run all discovered scenarios against the resolved provider set. | FR-07 |
| `qai run --scenario "<name>"` | Run exactly one named scenario; explicit "no matching scenario" error if absent (run nothing). | FR-06, 08 |
| `qai run --provider <name>[,<name>...]` | Run-level targeting floor override (FR-18b); composes with `--scenario` and run-all; per-scenario FR-18a step still wins per scenario. Takes provider/model **names only** (FR-19). Accepted names map to the supported adapter set in §3.4a (`openai`, `anthropic`, `google`/`gemini`; `ollama` tentative). | FR-18b, 19 |
| `qai run --json <path>` | Also write JSON report (additive; terminal still shown). Default path documented if omitted. | FR-14a |
| `qai run --html <path>` | Also write self-contained static HTML report (additive). | FR-14b |
| `--no-color` / honor `NO_COLOR` env | Force color-free, TTY-independent output. | ux §5 |
| `--tag <@tag>` *(deferred, Q2)* | Tag-based selection — **behind a feature stub**, not v1-default unless Q2 resolves yes; behave supports `--tags` natively so the cost to enable later is low. | FR-06 note, Q2 |

Backward-compat: greenfield, none. Exit codes: `0` = run completed (even with FAIL cells — a failed assertion is a *result*, not a CLI error); non-zero reserved for *operational* failure (e.g., bad invocation, zero providers configured per FR-17, unwritable `--json`/`--html` path). The "any assertion failed → non-zero" CI-gate behavior is a documented, opt-in `--fail-on-assert` flag rather than the default, so the report always renders.

### 3.4a Supported providers — explicit set + per-provider feasibility (FR-15/FR-18/FR-18a/FR-18b/FR-19)

The supported provider set is now named explicitly so the developer is not guessing. Each provider is a `ProviderClient` adapter (§3.1). The gating model is unchanged from FR-15 eligibility / FR-18 targeting — **except Ollama**, which forces a non-credential availability nuance flagged to the BA (§8 item 5). Provider/model names follow the `provider:model` form (FR-19, §3.3 `ModelRef`); a credential never appears in the targeting argument.

| Provider | Adapter status (v1) | Credential / availability gate | Notes |
|---|---|---|---|
| **OpenAI** | **Firm.** Standard adapter via `openai` SDK. | `.env` key (e.g. `OPENAI_API_KEY`) — FR-15 credential-presence eligibility. | Reference adapter (§7 task 8). MCP tool-call capture per §3.5. |
| **Anthropic** | **Firm.** Standard adapter via `anthropic` SDK. | `.env` key (e.g. `ANTHROPIC_API_KEY`) — FR-15. | Reference adapter (§7 task 8). |
| **Google (Gemini)** | **Firm.** Standard adapter via `google-genai` SDK. | `.env` key (e.g. `GOOGLE_API_KEY` / `GEMINI_API_KEY`) — FR-15. | Gemini exposes a general chat/generate API with function-calling that maps onto the same `ProviderClient.call()` + MCP-session-observer pattern (§3.5). Fits the standard adapter cleanly. |
| **GitHub Copilot** | **NOT VIABLE as a standard provider adapter in v1.** Named per the human's request, but does **not** fit the tool's "send an arbitrary prompt → get a response → observe MCP tool calls during that call" pattern. | n/a (no usable third-party completions credential of the `.env`-key shape this tool gates on). | **Feasibility finding (architect, my knowledge — not host-probed per Convention §12):** GitHub Copilot is effectively **IDE-embedded** (the Copilot agent inside VS Code / JetBrains, plus GitHub-hosted Copilot Chat). It does **not** publish a stable, documented, bearer-token general-purpose completions/chat endpoint that a standalone eval CLI can drive with a simple `.env` key the way OpenAI/Anthropic/Gemini do; the GitHub-platform model surfaces (Copilot API / GitHub Models) are gated behind GitHub-platform auth and oriented to in-platform integration, not arbitrary external prompt evaluation. **Conclusion: requires a confirmed, documented general-purpose Copilot completions API with a credential the CLI can hold; absent that it is not buildable as a peer of the other adapters and should not be promised in v1.** Listed here explicitly with this status so neither developer nor human mistakes it for a ready adapter. Some uncertainty acknowledged — if GitHub ships/confirms such an endpoint, it is a future adapter, not a v1 commitment. |
| **Ollama** | **TENTATIVE / OPTIONAL** (human said "maybe"). Standard-shaped local adapter is feasible **if** the availability nuance below is accepted. | **Not a credential.** Ollama is a **local / self-hosted** endpoint (default `http://localhost:11434`) with **no API key**, so FR-01/FR-15's "credential in `.env` gates eligibility" does **not** apply to it. Availability would instead be a **local-endpoint reachability / health check** (e.g. a short-timeout `GET {OLLAMA_HOST}/api/tags`) at run start; an unreachable endpoint ⇒ Ollama is simply absent from the eligible set (mirroring the missing-credential SKIPPED treatment, FR-03/16), not a crash. `OLLAMA_HOST` (an endpoint URL, **not** a secret) may be read from `.env`/env as configuration. | This availability path **materially differs from FR-15's credential-gating wording** ("credential presence governs eligibility"). That is a **spec-level nuance**, not just an implementation detail — flagged to the BA as Open feedback (§8 item 5); I do not edit `spec.md`. Ollama's tentative status is consistent with that open question: if FR-15 is not extended to admit a non-credential availability path, Ollama stays out of v1. The adapter shape itself (local OpenAI-compatible / native chat API) is straightforward; the blocker is the eligibility-model nuance, not the transport. |

**Summary of the named set:** OpenAI, Anthropic, Google (Gemini) are firm v1 standard adapters gated on `.env` credential presence (FR-15). GitHub Copilot is named but flagged not-viable-as-a-standard-adapter (no suitable general API). Ollama is tentative/optional and gated on a local reachability check rather than a credential — pending the BA's call on whether FR-15's eligibility wording accommodates a non-credential availability path.

### 3.5 MCP tool-call capture — feasibility (resolves architect feedback item 1 / Q4, FR-12)

**Mechanism.** For each model call that has MCP tools attached, the provider adapter opens an MCP `ClientSession` (Python `mcp` SDK) to the user's MCP server and passes the tool list to the model. We wrap that session so every `session.call_tool(name, arguments)` the model triggers is recorded into the `ResultCell.tool_calls` list before the result is returned to the model loop.

**What level is obtainable (the Q4 / FR-12 answer):**

- **Tool name — always (FR-12 MUST, satisfied).** The model's tool-call request carries the tool name; both the provider tool-call delta (OpenAI `tool_calls` / Anthropic `tool_use` blocks) and the MCP `call_tool` invocation expose it. This is the guaranteed floor.
- **Input arguments — SHOULD, captured when present.** The arguments the model emits for a tool call are part of the same tool-call request payload, so in practice they are available for the providers in scope. We record them and set `args_available=True`; if a transport ever omits them, `args_available=False` and the report says so rather than implying empty args (FR-11 spirit, no ambiguity).
- **Output / result — SHOULD, captured when present.** The MCP `call_tool` return value (the tool's result content) is captured when the round-trip completes through our session; `result_available` flags it. A tool call the model requested but that errored or never completed is recorded with `result_available=False` and the error noted.

**Conclusion for Q4 (non-blocking default confirmed):** tool **name is a reliable MUST**; **arguments and result are an obtainable SHOULD** for the in-scope providers via the MCP session wrapper, surfaced with explicit availability flags so the report never conflates "no args" with "args not captured." This matches the spec's MUST(name)/SHOULD(args+output) split exactly; no spec change needed. If the human later wants args+result promoted to MUST for v1 (Q4), the capture path already produces them — it becomes a reporting/validation policy change, not new plumbing.

### 3.6 Gherkin parsing feasibility — FR-04b "both/neither" + FR-18a targeting (resolves feedback item 2)

The concern: can a non-Node Gherkin toolchain (a) detect that a scenario uses **both** prompt-source modes or **neither** (FR-04b), and (b) carry the FR-18a provider-targeting step and FR-04c assertion steps **without parser ambiguity**, regardless of final wording (wording is a pending BA+QA pass — I do not set it).

**Answer: yes, and the design makes ambiguity structurally impossible — independent of the eventual phrasing.**

1. **Distinct step keywords, anchored whole-string matching.** behave matches each Gherkin line against registered step definitions using the `parse`/`cfparse` matcher, which anchors the **entire** line. The three vocabularies live in separate, lexically distinct step phrases (per spec §9.1/§9.2/§9.4 sketches — prompt-source subject = "the prompt"/"the prompt template"; assertion subject = "the response"/"the tool"; targeting subject = "the model under test"). Because matching is whole-line anchored, no single authored line can match a prompt-source step *and* an assertion step *and* a targeting step — there is no partial/substring match. behave additionally raises `AmbiguousStep` at registration if two patterns could match the same line, giving us a **build-time guard** (a step-definition unit test, owned by SDET) that fails CI if a future wording change introduces overlap. This is exactly the collision guard ux §7 item 1 / spec §9.4 asks QA to own — the toolchain supports it natively.

2. **"Both present / neither present" is detected by a plan-builder invariant, not by the parser.** behave runs a scenario's steps and we accumulate state into its `EvaluationPlan`. The inline-prompt step sets `prompt_source = Inline(...)`; the template-file step sets `prompt_source = TemplateFile(...)`. After the scenario's steps are gathered (and crucially, **before any model call** — at `list`/validation time too), a validator asserts **exactly one** prompt source was set:
   - zero set ⇒ authoring error "scenario `<name>` in `<file>`: no prompt source (expected an inline-prompt step or a prompt-template step)";
   - two set ⇒ authoring error "scenario `<name>` in `<file>`: both inline-prompt and prompt-template steps present — choose one".
   This is FR-04b's exact requirement, evaluated deterministically and reported with scenario+file+offending steps (ux §3 C2 ambiguity state). It does not depend on the final step wording — only on the two modes being two distinct, separately-registered steps, which §9.1 already mandates.

3. **FR-18a targeting composes cleanly and is repeatable.** The targeting step is a `Given`-style step whose handler **appends** a `ModelRef` to `plan.targeted_models`, so the repeatable form ("pin more than one provider/model") is just the step firing multiple times — no special grammar. It does not collide with prompt-source (different subject) or assertion (different keyword + subject) steps, and the build-time `AmbiguousStep` guard backstops any future wording drift.

4. **Wording independence.** None of the above depends on the final ratified phrases (the BA+QA Gate-1 step-phrase pass owns those). The plan only requires that the three vocabularies remain **separately-registered, whole-line-distinct steps** — a property the SDET enforces with a registration/collision test. I file this as cross-agent feedback to BA+QA/SDET (see §8 / state.md) so the eventual wording is validated against the live behave matcher, not just by eye.

**Tag selection (Q2):** behave's native `--tags` would satisfy FR-06's tag path with near-zero added cost. Per spec Q2 default it stays deferred (scenario-name + run-all only) but the engine leaves the seam open.

### 3.7 Non-TTY / CI-safe progress output (resolves feedback item 3, ux §4/§7 item 3)

Treated as a **real implementation fork**, not cosmetic. The engine emits a `ProgressEvent` (`started` / `finished(outcome)`) per (scenario × model) cell to a `ProgressEmitter` interface with two implementations selected at startup from `Console.is_terminal` and `NO_COLOR`/`--no-color`:

- **TTY mode:** a rich live region showing in-flight cells and a running `[done/total]` counter; updates in place. Color is **never the only signal** — every outcome also carries a text label (`PASS`/`FAIL`/`ERROR`/`SKIPPED`), ux §5.
- **Non-TTY mode (piped to file / CI log):** rich's live region is disabled; instead one **append-only plain line per state transition** — e.g. `[3/8] "Refund tone check" × anthropic:claude-… → start` then `… → PASS (1,204 tok)`. No ANSI, no in-place redraw, no spinner glyph that turns into garbage in a log. This guarantees ux §4's "the human can always tell the run is alive and roughly how far through it is" holds when stdout is not a TTY — the canonical CI case.

Liveness in non-TTY mode does **not** depend on color or animation (ux §5 reduced-motion concern is subsumed). The progress stream and the final report are distinct: progress goes to **stderr**, the report to **stdout**, so piping the report to a file (or `--json`) does not interleave progress noise into it, and a CI log still shows progress on stderr.

### 3.8 Static HTML report — single self-contained file (resolves feedback item 4, FR-14a/14b)

I own templating / JSON / file-naming / output-path here (tech-free by design in the spec).

- **JSON (FR-14a):** stdlib `json.dump` of the `ResultSet` (after redaction) — same per-(test case, model) detail + summary as the terminal report. Stable key schema documented in the developer task notes. Default path when `--json` given without a value: `./qai-report-<UTC-timestamp>.json`.
- **HTML (FR-14b):** one Jinja2 template rendered to **one file** with **all CSS inlined in a `<style>` block, no external `<link>`/`<script src>`/font/CDN/network reference, and no JavaScript required for the content to be perceivable.** It opens via `file://` with no server, no network, no separate `view` process — confirmed by Story 4 AC8. Default path: `./qai-report-<UTC-timestamp>.html`. Semantic HTML per ux §5 (proper heading hierarchy, `<table>` with `<th scope>` for the detail grid, text outcome labels not color-only, WCAG-AA 4.5:1 contrast). If any future interactivity (sort/filter) is wanted, it must be inlined, optional, and degrade to full static content — but it is **not** in v1 scope.
- **Distinct from backlog 003.** This file is a local artifact the CLI writes and the user double-clicks. It is explicitly **not** a hosted/served viewer and shares no component with `specs/003-hosted-report-viewer/` (untouched). The "no server / no network / single file" property is the hard line that keeps these separate, and it is directly testable (Story 4 AC8): open `file://…html` with networking disabled and the full report must render.
- **Write-failure handling (ux §3 C6/C7):** an unwritable path or disk-full is a **named, distinct** error on stderr and a non-zero exit — never a silent fallback to "terminal only," which would look like success (ux §3 error state).

---

## 4. Non-functional targets (concrete)

Tied to spec NFRs and ux requirements. LLM call latency is provider-dominated and not something this CLI controls; targets below are for the CLI's own overhead and behavior, stated as concrete numbers.

| Target | Number | Source |
|---|---|---|
| `qai list` (discover + validate) over ≤100 scenarios | < 1.5 s wall, no network | ux §4 cheap pre-check; FR-04/05 |
| CLI startup → first progress line emitted (excluding model latency) | < 750 ms p95 | NFR-Reliability-01 visible liveness |
| Per-cell CLI overhead around a provider call (serialize req, capture trace, eval assertion, build cell) | < 50 ms p95 (excludes the network/model time) | engine efficiency |
| Concurrency cap (bounded semaphore, default) | 8 in-flight cells, configurable via flag/config | rate-limit/cost blast-radius; NFR-Reliability-01 |
| Failure isolation | 1 cell failing → 0 sibling cells aborted; run completes all attempted cells | NFR-Reliability-01, FR-03, FR-14 |
| Memory ceiling for a 50-scenario × 5-model run holding all cells in memory before render | < 256 MB RSS (results are small structured records, not raw model streams retained) | stateless design §3.3 |
| Progress visibility in non-TTY | ≥ 1 plain status line per cell state transition on stderr | ux §4/§7.3, §3.7 |
| Secret leakage | **0** credential bytes in stdout, stderr, JSON, HTML, or any tracked file — under all paths including auth-failure | NFR-Security-01, FR-02 (verified by scanner + auth-failure output inspection) |
| Color-independence | report 100% legible with all ANSI stripped (`NO_COLOR`/pipe) | ux §5 (literal acceptance check) |
| HTML report | renders fully from the single file with networking disabled, no JS required | FR-14b, Story 4 AC8 |
| Error budget | per-provider transient failure (timeout/rate-limit/MCP-unreachable) → recorded ERROR cell, run continues; **no** uncaught whole-run crash on any single-provider fault | NFR-Reliability-01 |

---

## 5. Security considerations (handoff to security-engineer)

The security-engineer's `security-review.md` is the authoritative source; this is the architect's view of the attack surface so the parallel review can target it.

- **Credential confinement (FR-01/02, NFR-Security-01) — primary surface.** Keys enter only via `.env` → a single loader → an immutable `Credentials` object injected into provider adapters. The structural rule (only the adapter layer sees a key; reporters receive an already-redacted `ResultSet`; no key ever enters a `ResultCell` or `ErrorInfo`) is what makes "no key in output/report under any path, including error paths" enforceable and testable. Auth-failure error messages are constructed from provider error *type/status*, never echoing the key or request auth header (FR-02, Story 1 AC4).
- **Secret scanning gate (CONVENTIONS §7/§10, state Tooling notes).** No scanner is currently runnable on this machine (`betterleaks` unbuilt / no Go; `gitleaks` absent) — this is the security-engineer's call to resolve (build vs. install) and wire as the pre-commit gate, and to confirm it covers `.feature` files and report-output fixtures, not just source. I do **not** install/build it in this pass. Flagging that the gate must be live before the developer's first commit.
- **HTML injection (XSS-in-a-file).** Model output, tool arguments/results, and scenario text are **untrusted** and are interpolated into the HTML report. Jinja2 autoescaping MUST be on for the HTML template; no `| safe` on any model/tool/user-derived value. Even though the file opens `file://` with no server, a crafted model response could otherwise inject script that runs in the reviewer's browser — so the no-JS-required baseline (§3.8) plus autoescaping is both an a11y and a security property. Flagged for the security-engineer's OWASP pass.
- **MCP server trust boundary.** The MCP server is the user's own (spec scope), but its tool results flow into the report as untrusted text — same autoescape rule applies. The CLI does not host or author MCP servers (out of scope §6).
- **Template-file / path handling (FR-04a template mode).** Prompt-template file paths and JSON-schema paths (FR-04c) come from `.feature` files. Path traversal / reading arbitrary files is a consideration; recommend resolving them relative to the project root and rejecting escapes — flagged for the security-engineer.
- **Dependency supply chain.** All deps are permissive-licensed and widely used; recommend the CI pipeline (DevOps) run a dependency vulnerability scan. No dependency on promptfoo.

### `betterleaks` / scanner note for this architect pass

Per CONVENTIONS §7 I would run `betterleaks` on changed paths before committing plan.md. plan.md contains **no** secrets (only provider-name examples like `openai:gpt-5` and the literal filename `.env`). The scanner is not installed on this machine (documented in state Tooling notes and the security-engineer's start entry); per the coordinator's standing instruction the scanner-absence is the security-engineer's action item, not mine to fix mid-plan. I assert by inspection that this deliverable introduces no credential-shaped strings; the live scanner gate must be in place before any *code* commit.

---

## 6. Risks & mitigations

| Risk | Likelihood | Impact | Mitigation |
|---|---|---|---|
| Step-phrase wording (pending BA+QA pass) accidentally creates a collision across the 3 vocabularies | Med | High (parser ambiguity, FR-04b/18a) | Whole-line anchored matching + behave `AmbiguousStep` registration guard + an SDET collision test that fails CI on overlap (§3.6). File feedback to BA+QA/SDET. |
| Provider SDK differences in surfacing MCP tool-call args/result | Med | Med (FR-12 SHOULD) | Capture via MCP session wrapper + `args_available`/`result_available` flags; name is the guaranteed floor; report never implies missing≡empty (§3.5). |
| Secret scanner not runnable ⇒ pre-commit gate missing at first code commit | High (current state) | High (NFR-Security-01) | Security-engineer resolves build/install + wires gate before developer's first commit; tracked in state Tooling notes. |
| HTML report XSS from untrusted model/tool/scenario text | Med | Med/High | Jinja2 autoescape on, no `\| safe`, no-JS-required baseline (§3.8/§5). Security-engineer OWASP pass. |
| Non-TTY progress regressing to silence in CI | Med | Med (ux §4) | Dual-mode emitter is a designed fork with a test asserting ≥1 stderr line/cell in non-TTY (§3.7). |
| Async fan-out masking a single-cell crash as a run abort | Low | High (NFR-Reliability-01) | Per-cell try/except → ERROR cell; `gather(return_exceptions=True)`/TaskGroup; reliability test (§3.2). |
| `behave` end-user ergonomics (it's normally a test runner) leaking into UX | Low | Med | We drive behave **in-process** as a parsing/selection engine behind `qai`; the user never invokes `behave` directly — they use `qai list`/`qai run` (§3.1). |
| Cross-OS path/encoding issues (C1) | Low | Med | `pathlib` everywhere, UTF-8 explicit, no shell-specific assumptions; CI matrix (DevOps) on macOS/Linux/Windows. |
| Python version skew on user machines | Med | Low/Med | `pyproject` `requires-python = ">=3.11"`; `pipx`/venv install isolates; documented in setup (NFR-Usability-01). |

---

## 7. Implementation breakdown (ordered; each task names its driving test, to be linked to `test-cases.md`)

TDD per CONVENTIONS §6 — SDET writes the failing test first; tasks are ordered so each builds on a green predecessor.

1. **Project scaffold** — `pyproject.toml` (PEP 621, `requires-python>=3.11`, `qai` console script), package layout, `.env.example`, pinned dev deps. *Test:* `qai --help` exits 0 and lists `list`/`run` (smoke).
2. **`.env` loader → `Credentials`** — single choke point; never logs values. *Test:* loads keys; missing key ⇒ provider absent from credentialed set; **no key value in any log/stdout** (FR-01/02).
3. **Feature discovery + behave parse + `qai list`** — one row per scenario + file path; parse error names file+location; one bad file doesn't blank the list. *Tests:* FR-04/05; ux §3 C2 empty/parse/collision states.
4. **EvaluationPlan builder + prompt-source invariant (FR-04b)** — distinct inline/template steps; exactly-one validator with scenario+file error; both/neither detected at `list` time. *Tests:* FR-04a/04b both-present, neither-present, valid-each-mode.
5. **Step-vocabulary registration + collision guard** — register prompt-source, assertion (FR-04c), targeting (FR-18a) steps; behave `AmbiguousStep` guard test. *Test:* SDET collision/registration test (§3.6) — fails on overlap. *(Final wording per BA+QA pass — test asserts distinctness regardless of wording.)*
6. **Assertion vocabulary (FR-04c)** — text-contains/regex (`re`), JSON-schema (`jsonschema`), tool-call assertions; each `AssertionResult` carries its category. *Tests:* one per category incl. failure attribution (Story 4 AC6).
7. **Provider/model resolution (FR-18/18a/18b/15/19)** — pure precedence fn: FR-18a step > `--provider` flag > all-configured floor; names-only, never a credential. *Tests:* precedence matrix; FR-19 (no secret accepted in selection).
8. **Provider adapter interface + the firm credentialed adapters (OpenAI, Anthropic, Google/Gemini)** — `ProviderClient.call()`, token capture, credential injected; the explicit supported set per §3.4a. *Tests:* mocked SDK per adapter; missing-credential ⇒ SKIPPED(MISSING_CREDENTIALS) (FR-03/16); zero providers ⇒ pre-flight FR-17 message, no calls. **GitHub Copilot is intentionally NOT implemented** here — flagged not-viable-as-a-standard-adapter in §3.4a (no general completions API). **Ollama is deferred** behind the §8-item-5 BA decision on FR-15's non-credential availability nuance; if accepted, its adapter is added as a local-reachability-gated provider (health check, not `.env` key), tracked as task 8a, not part of this task's firm scope.
9. **MCP session wrapper + tool-call trace (FR-10/11/12)** — record name always, args/result with availability flags; `ToolCapture` enum NONE_INVOKED vs NOT_APPLICABLE. *Tests:* tool-invoked, zero-tools-invoked-explicit, not-applicable distinction (FR-11).
10. **Async engine + failure isolation (NFR-Reliability-01, FR-03/14)** — bounded-semaphore fan-out; per-cell try/except → typed Outcome; outcome taxonomy PASS/FAIL/ERROR/SKIPPED. *Tests:* one cell errors → siblings complete; FAIL≠ERROR distinction.
11. **Progress emitter dual-mode (§3.7, ux §4/§7.3)** — TTY live vs non-TTY periodic plain lines on stderr; color-independent. *Tests:* non-TTY emits ≥1 stderr line/cell; output legible with ANSI stripped.
12. **Terminal reporter (rich, NFR-Reporting-01)** — summary + per-cell detail; outcomes labeled in text not color-only; `NO_COLOR`/non-TTY honored; redacted input only. *Tests:* color-stripped legibility; secret-redaction; FR-09/13/14.
13. **JSON reporter (FR-14a)** — same detail+summary; stable schema; default path. *Test:* JSON content parity with terminal; write-failure named error.
14. **HTML reporter (FR-14b, §3.8)** — single inlined file, autoescaped, no JS/network needed, semantic + WCAG-AA. *Tests:* `file://` renders fully offline (Story 4 AC8); autoescape blocks injected script; no external refs in output; write-failure named error.
15. **Run exit-code semantics + `--fail-on-assert`** — `0` on completion regardless of FAIL cells; non-zero on operational failure / opt-in assert-gate. *Tests:* FR-17 non-zero, FAIL-cells exit 0 by default.

---

## 8. Open questions / cross-agent feedback (tracked in `state.md`)

1. **→ BA + QA + SDET (step-phrase collision validation).** The three step vocabularies (prompt-source §9.1, assertion §9.2, targeting §9.4) must be *separately-registered, whole-line-distinct behave steps*. When the BA+QA Gate-1 wording pass finalizes phrasing, validate it against the live behave matcher (anchored `parse` expressions + `AmbiguousStep` registration guard), and have the SDET keep a collision test that fails CI if any future wording change introduces overlap (§3.6). The plan's parsing guarantees hold for any wording that preserves whole-line distinctness — this feedback asks that the chosen wording preserve it.
2. **→ security-engineer (already in parallel).** Attack surface enumerated in §5: credential confinement, HTML-report autoescape/XSS, template-file/schema path-traversal, and the still-unresolved secret-scanner gate (must be live before the developer's first code commit). HTML autoescape + no-JS-required baseline is both a11y and security — please confirm in the OWASP pass.
3. **→ BA (informational, Q4/FR-12).** §3.5 confirms tool **name** is a reliable MUST and **args+result** an obtainable SHOULD for in-scope providers via the MCP session wrapper, surfaced with availability flags. No spec change needed; if the human later promotes args+result to MUST (Q4), the capture path already yields them — it becomes a reporting-policy change, not new plumbing.
4. **→ BA / coordinator (documentation ownership, ux §6/§7 item 2 gap).** NFR-Usability-01 and ux Journey 1 depend on "documented setup instructions" whose owner/artifact the spec doesn't name. Technically this is a README + `qai --help` text; flagging that ownership (BA copy vs. developer `--help` strings) should be assigned so it doesn't fall through a crack. Not a Gate-2 blocker.
5. **→ BA (FR-15 non-credential availability nuance — Ollama).** v1.1 names the supported providers explicitly (§3.4a). **Ollama** is a local/self-hosted endpoint with **no API key**, so FR-15's "credential presence governs eligibility" does not literally apply to it — its availability would be a local-endpoint reachability/health check, not a `.env` credential. This is a **spec-level wording nuance**, not just an implementation detail: FR-15 as written gates eligibility on credential presence only. **The BA owns whether FR-15's wording should accommodate a non-credential "availability" path** (e.g. "credential presence, or — for credential-less local providers — endpoint reachability, governs eligibility"). I do not edit `spec.md`. Ollama is kept **tentative/optional** in the plan pending this BA decision; if FR-15 is not extended, Ollama stays out of v1. **Also informational for the BA:** §3.4a records that **GitHub Copilot** (requested by the human) does not expose a general-purpose third-party completions API and so is not viable as a standard provider adapter — named but not promised for v1. Neither item blocks Gate 2.

**No blocking clarifying question is being routed to the human at this time.** The four original architect-directed feedback items are resolved in-plan (§3.5, §3.6, §3.7, §3.8); the additional items above (incl. the new item 5 Ollama/FR-15 nuance to the BA) are coordination flags, none of which blocks Gate 2.
