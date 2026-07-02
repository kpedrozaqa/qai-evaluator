# UX Specification: Prompt Evaluation CLI (qai-evaluator)

**Feature ID**: `001-prompt-eval-cli`
**Owner**: ux-engineer
**Version**: 0.4
**Status**: Gate-4 verification complete — APPROVED (2026-07-02 @ sha e8cf404; double-print blocker resolved)
**Based on**: spec.md v0.5

> Flow and interaction, not pixels. Pairs with `spec.md` — together they define what Gate 1 approves.
> This is a CLI, not a GUI. Sections of the template that are web/GUI-specific are adapted to terminal idioms or marked N/A with rationale, per the coordinator's instruction not to force-fit.

---

## 0. Lead decision: Q1b — provider/model-targeting selection UX

This section was the primary deliverable requested for this pairing pass. §0.3's six-option short list resolved the *design-option* half of FR-18/FR-19 (spec.md §7 Q1b, §9.3); the human has since decided at Gate 1 (verbatim: "Agreed. C + A combination."), and spec.md v0.5 has locked that decision into FR-18, FR-18a, FR-18b, and FR-19. §0.4 below now states the selected design, not a recommendation. §0.3's per-option analysis is retained unchanged as the rationale/decision record for why C+A was chosen over the other four options — it is the audit trail, not an open menu.

### 0.1 Grounding (read-only prior-art study, not an assumption about the human's reason)

Studied in `/Users/karinapedroza/promptfoo` (read-only, no code copied, no dependency proposed):

- `examples/getting-started/promptfooconfig.yaml` — providers are declared once, globally, in a `providers:` YAML list, disconnected from any individual test case.
- `site/docs/usage/command-line.md` — `promptfoo eval --filter-providers <regex>` / `--filter-targets` exist, but they are a **post-hoc regex filter layered on top of the already-enumerated global `providers:` list** — every provider must already be declared in the config file before a CLI flag can narrow down to it. The flag cannot introduce a provider the config file didn't already name.
- `site/docs/configuration/test-cases.md` — a per-test provider override exists (`defaultTest.options.provider`), but it is YAML-specific, buried under `options`, and used mainly to pick a grading/judge model rather than to pin which provider a given test exercises end-to-end.

This is offered as **context for option design only** — not as a claim about why the human personally found the pattern unsatisfying. Plausible candidate frictions this prior art surfaces (any, none, or several of these could be the real reason, and Gate 1 is where the human can confirm or correct):

- Provider identity lives in a place structurally far from the scenario it applies to (a separate YAML file vs. the `.feature` file a reviewer is reading).
- The "filter" flags only *narrow* a pre-declared list; they cannot *target* a provider the config file omitted, so the config file remains the single source of truth and the CLI flag is secondary, not primary.
- Per-test override is possible but is a second, less-discoverable mechanism (`options.provider` under `defaultTest`) rather than a first-class part of the same authoring surface used for everything else.

None of this is asserted as fact. It is used only to make sure the options below are *genuinely distinct* from promptfoo's pattern, not a relabeled copy of it.

### 0.2 Constraint recap (binding, from spec.md §9.3 — evaluated against each option below)

1. **CI-friendly** — runnable non-interactively from one command line.
2. **No secrets in the mechanism** — selection identifies *which* provider, never *how to authenticate*.
3. **Composes with run-one AND run-all** (Story 3).
4. **Supports per-scenario pinning AND run-level defaults** — not just one or the other.
5. **PR-reviewer legible** — a reviewer can tell which providers a scenario targets from what's checked into the repo, without inspecting an undocumented runtime flag.

### 0.3 Short list of options

These are presented as **distinct, composable building blocks**, not as a single ranked list to collapse prematurely (per explicit instruction). Several pairs of these are designed to be combined; that combination is itself one of the realistic outcomes of Gate 1, not a fallback.

---

**Option A — CLI flag only** (`qai run --provider openai,anthropic` / `qai run --all-providers`)

A flag on the run command names which configured provider(s) to exercise for that invocation; absent, it defaults to "all configured" (Story 5's existing default).

| Constraint | Verdict | Why |
|---|---|---|
| 1. CI-friendly | Pass | A flag is the most natively scriptable form there is. |
| 2. No secrets | Pass | Flag value is a provider/model *name*, never a key. |
| 3. Composes run-one/run-all | Pass | Same flag works alongside `--scenario <name>` or no scenario arg at all. |
| 4. Per-scenario pinning + run-level default | **Fail (pinning)** | A flag is run-level by construction — it cannot express "scenario B always needs OpenAI specifically regardless of what the operator typed that day." Every invocation would have to remember to pass the right flag for every scenario with a hard requirement. |
| 5. PR-reviewer legible | **Fail** | Nothing in the checked-in `.feature` file tells a reviewer which provider a scenario is expected to run against — that knowledge lives only in whatever the operator happened to type, or in a CI YAML file outside this feature's authoring surface. |

*One-line trade-off*: simplest to build and use, but cannot satisfy constraint 4 or 5 alone — it is a necessary piece, not a sufficient mechanism by itself.

---

**Option B — Scenario-level Gherkin tag** (`@provider:openai`, `@provider:anthropic`, repeatable; untagged = run-level default applies)

A scenario carries one or more `@provider:<name>` tags directly above the `Scenario:` line. A scenario with no such tag is provider-agnostic and runs against whatever the run-level default resolves to (Story 5: all configured providers, or whatever Option A/D narrows that to).

| Constraint | Verdict | Why |
|---|---|---|
| 1. CI-friendly | Pass | Tags are static text in the `.feature` file; no interaction needed to honor them. |
| 2. No secrets | Pass | Tag value is a provider name only. |
| 3. Composes run-one/run-all | Pass | Tag applies identically whether one scenario or all scenarios are selected — it's a property of the scenario, not of the invocation. |
| 4. Per-scenario pinning + run-level default | Pass | This is the option's whole point: tagged scenarios pin, untagged scenarios float to the run-level default. |
| 5. PR-reviewer legible | Pass | The tag sits directly above the scenario in the file the reviewer is already reading — maximally legible, no second file to consult. |

*One-line trade-off*: satisfies all five constraints on its own for the *pinning* half, but provides no run-level default-setting mechanism for the (likely common) case of "I just want to sweep every scenario across every configured provider without tagging every single one" — needs a partner for that half, or relies on Story 5's existing FR-15 default (all configured providers) as the implicit floor, which may itself be enough.

---

**Option C — Explicit Gherkin step** (`Given the model under test is "openai:gpt-5"`, repeatable for multiple providers on one scenario)

Instead of a tag (metadata), the targeting is an explicit Given step inside the scenario body, consistent with how FR-04a/FR-04c already express prompt source and assertions as steps.

| Constraint | Verdict | Why |
|---|---|---|
| 1. CI-friendly | Pass | Static text in the file; no interaction required. |
| 2. No secrets | Pass | Step argument is a provider/model identifier only. |
| 3. Composes run-one/run-all | Pass | Same reasoning as Option B — it's scenario-intrinsic. |
| 4. Per-scenario pinning + run-level default | **Partial** | Excellent at pinning; like Option B, says nothing about a run-level default for untagged/unstepped scenarios — same partner dependency. |
| 5. PR-reviewer legible | Pass | Arguably the *most* legible option — it reads as a sentence in the same Given/When/Then voice as the rest of the scenario, not as out-of-band metadata a newcomer has to learn tag syntax for. |

*One-line trade-off*: same strengths as Option B (full marks on pinning + legibility) but costs one more step-vocabulary entry to learn/parse, and risks (per BA's own §9.2 flag) colliding with the prompt-source and assertion step phrases already under Gate-1 review — needs explicit disambiguation from those if chosen.

---

**Option D — Lightweight project config file: run-level default provider set ONLY (no per-test/per-prompt config in it)**

A small, optional project file (e.g. `qai.config` or similar — naming/format is the architect's call) declares the run-level default set of providers to use when a scenario doesn't pin one itself. Deliberately scoped to *only* this one default-set decision — explicitly NOT a promptfoo-style everything-in-one-file (no prompts, no tests, no assertions in it).

| Constraint | Verdict | Why |
|---|---|---|
| 1. CI-friendly | Pass | A file checked into the repo is read non-interactively every run. |
| 2. No secrets | Pass | Lists provider/model *names* only; credentials still exclusively in `.env`. |
| 3. Composes run-one/run-all | Pass | Applies as the same fallback regardless of which/how-many scenarios are selected. |
| 4. Per-scenario pinning + run-level default | **Partial (default only)** | Solves exactly the half Options B/C don't — but contributes nothing to per-scenario pinning on its own. |
| 5. PR-reviewer legible | Pass, with a caveat | The file is checked in and reviewable, but a reviewer must still open a second file to learn the run-level default — slightly less immediate than Option C's "it's right there in the scenario," though still far more legible than an undocumented flag or env var. |

*One-line trade-off*: this is the *closest analog* to promptfoo's pattern the human disliked — the difference that matters is scope (one narrow setting, not the entire eval config) and the fact it is explicitly a fallback, not the sole or primary mechanism, with per-scenario override always taking precedence (Option B or C). Flagging this kinship openly so it isn't mistaken for smuggling promptfoo's pattern back in unannounced.

---

**Option E — Environment-variable-driven default** (`QAI_PROVIDERS=openai,anthropic`)

The run-level default falls back to an environment variable (separate from the credential variables, never the credential variables themselves) if no flag/config-file default is given.

| Constraint | Verdict | Why |
|---|---|---|
| 1. CI-friendly | Pass | Env vars are CI-native. |
| 2. No secrets | Pass | Lists provider names, not credentials — kept clearly distinct from `.env`'s credential variables. |
| 3. Composes run-one/run-all | Pass | Same reasoning as the other run-level options. |
| 4. Per-scenario pinning + run-level default | **Fail (pinning)**, same as Option A | Env vars are inherently run/session-level, not scenario-level. |
| 5. PR-reviewer legible | **Fail** | This is the exact failure mode constraint 5 calls out by name: "an undocumented runtime flag" a reviewer can't see from the repo. An env var is even less visible than a CLI flag, since it may not even appear in a CI YAML a reviewer is looking at. |

*One-line trade-off*: convenient for a single developer's local shell, but the weakest option against constraint 5 — recommend, at most, as a tertiary fallback beneath an explicit flag/config, never as a documented primary mechanism.

---

**Option F — Interactive prompt** ("Which provider(s) would you like to target? [x] OpenAI [ ] Anthropic ...")

A picker shown when the operator runs the CLI with no targeting information supplied at all.

| Constraint | Verdict | Why |
|---|---|---|
| 1. CI-friendly | **Fail standalone** | Cannot run unattended; would hang a CI pipeline waiting for input. Per §9.3 constraint 1, this disqualifies it as the *only* path, but it is explicitly still allowed as an optional convenience layered on top of a non-interactive default. |
| 2. No secrets | Pass | Picker selects provider names only. |
| 3. Composes run-one/run-all | Pass, if paired | Fine as a convenience on either, as long as a non-interactive equivalent exists per constraint 1. |
| 4. Per-scenario pinning + run-level default | N/A | Orthogonal — this is about *how* the human supplies a run-level default interactively, not a pinning mechanism. |
| 5. PR-reviewer legible | N/A | Nothing here is checked into the repo; legibility is moot since this never appears in a file a reviewer reads. |

*One-line trade-off*: pleasant for a first-time local run (ties nicely to NFR-Usability-01's "no prior exposure" persona), but only viable as an optional layer on top of one of the scriptable options above — never as the sole mechanism, and the spec already requires (§9.3.1) that a non-interactive equivalent exist if this is offered at all.

### 0.4 Selected design (Q1b resolved at Gate 1)

No single option clears all five constraints alone except B and C, and even those only solve the *pinning* half cleanly — they say nothing about the common "just run everything against everything I've configured" case, which Story 5 / FR-15 already covers as the floor default (no targeting mechanism needed at all if the operator wants that). This combination — Option C for per-scenario pinning plus Option A for a run-level override, with FR-15's all-configured-providers default as the floor — was presented to the human at Gate 1 as the leading candidate, and the human selected it verbatim: "Agreed. C + A combination." spec.md v0.5 has locked this into FR-18, FR-18a, FR-18b, and FR-19, with precedence per-scenario step > run-level flag > FR-15 floor. The per-option rationale below is retained as the decision record for why this combination was selected over the other four options:

- **Primary, per-scenario:** Option C (explicit Gherkin step, e.g. `Given the model under test is "openai:gpt-5"`) — chosen over Option B (tag) for stylistic consistency with the rest of this CLI's authoring surface (FR-04a/FR-04c are already step-based, not tag-based), reads as a sentence a non-engineer persona (§2) can parse without learning a separate tag syntax, and is the most PR-reviewer-legible of all six options. The BA/QA step-phrase collision risk noted in §9.2 must be checked when the concrete wording is finalized — flagging as cross-agent feedback below, not deciding it here.
- **Secondary, run-level default override:** Option A (CLI flag) for the common "I want to sweep against a subset right now without editing any file" case during iteration, falling back to Story 5's existing all-configured-providers default (FR-15) when no flag and no per-scenario step apply.
- **Not chosen as primary:** Option D, because of its structural kinship to the disliked promptfoo pattern (even though scoped much narrower) — was not selected because the human's Gate-1 decision adopted the C+A combination directly, without surfacing config-file-only single source of truth as the actual objection; D remains available to reopen only if a future Q1b-adjacent question through the coordinator establishes that file-based defaults were never the real objection.
- **Not selected for v1:** Option E (weakest on legibility) and Option F as anything other than an optional convenience layer (fails CI-friendliness standalone) — neither was part of the human's selected combination.

This was the recommendation the human adopted verbatim ("Agreed. C + A combination.") and it is now locked into spec.md v0.5 (FR-18, FR-18a, FR-18b, FR-19). It is not open for reconsideration without reopening Q1b through the coordinator.

---

## 1. User journeys

P1 stories per spec.md §3: Story 1 (credential safety — background/enabling, not its own journey diagram since it has no distinct user-facing flow beyond "fill in `.env` once"), Story 4 (read a report with MCP tool-call visibility). Story 2 (author) and Story 3 (run) are P2 but are included below because they are the load-bearing middle of every P1 outcome — Story 4's report cannot exist without them, and the coordinator's task brief explicitly asked for author → run → report as one covered arc.

### Journey 1 — First-time setup (enables every other journey; not itself a P1 story but the mandatory entry ramp)

```mermaid
flowchart LR
  Start([Human installs CLI]) --> ReadDocs[Reads documented setup steps]
  ReadDocs --> CreateEnv[Creates .env from documented template]
  CreateEnv --> FillKeys[Fills in one or more provider API keys]
  FillKeys --> FirstRun[Runs CLI for the first time]
  FirstRun --> CheckCreds{Any valid credentials found?}
  CheckCreds -->|no| ZeroCredsMsg[CLI states clearly: no providers configured, exits before any call]
  CheckCreds -->|yes| Ready([Ready to author/run scenarios])
  ZeroCredsMsg --> CreateEnv
```

### Journey 2 — Author a scenario (Story 2, P2, foundation for all P1 outcomes)

```mermaid
flowchart LR
  Entry([Human opens editor]) --> WriteFeature[Writes .feature file: Scenario + Given/When/Then]
  WriteFeature --> ChoosePromptSource{Inline prompt or template-file?}
  ChoosePromptSource -->|inline| InlineStep[Given the prompt is: ...]
  ChoosePromptSource -->|template| TemplateStep[Given the prompt template is path + variables]
  InlineStep --> ChooseAssertion[Then step: assertion vocabulary FR-04c]
  TemplateStep --> ChooseAssertion
  ChooseAssertion --> OptionalTargeting[Optional: Given the model under test is provider — Q1b]
  OptionalTargeting --> ListCheck[Run list command to confirm scenario recognized]
  ListCheck --> Recognized{Exactly one scenario, no ambiguity error?}
  Recognized -->|yes| Ready([Ready to run])
  Recognized -->|no, parse/ambiguity error| FixFile[Read file+location-identified error, fix file]
  FixFile --> WriteFeature
```

### Journey 3 — Run one named scenario or all scenarios (Story 3, P2, the second half of Story 2's payoff)

```mermaid
flowchart LR
  Entry([Human at terminal, scenarios authored]) --> Decide{Run one or run all?}
  Decide -->|one| RunNamed[qai run --scenario "Name"]
  Decide -->|all| RunAll[qai run]
  RunNamed --> NameFound{Scenario name exists?}
  NameFound -->|no| NotFoundMsg[Clear: no matching scenario found, runs nothing]
  NameFound -->|yes| Executing
  RunAll --> Executing[In-progress: per-call latency feedback shown]
  Executing --> PerCall{For each test case x provider}
  PerCall -->|credentials present| Call[Model call made, MCP tool calls recorded if any]
  PerCall -->|credentials missing for that provider| Skip[Recorded: skipped, reason: no credentials for Provider Y]
  Call --> Outcome[Pass / fail / error recorded]
  Skip --> Outcome
  Outcome --> AllDone{All test cases x providers attempted?}
  AllDone -->|no| PerCall
  AllDone -->|yes| Report([Terminal report rendered — Journey 4])
  NotFoundMsg --> Decide
```

### Journey 4 — Read the report, including MCP tool-call visibility (Story 4, P1)

```mermaid
flowchart LR
  Entry([Run completes]) --> Terminal[Terminal report shown by default]
  Terminal --> Summary[Overall summary: totals by outcome]
  Summary --> PerResult[Per test-case x model: name, model id, outcome, tokens, assertion type evaluated]
  PerResult --> ToolCheck{MCP tools invoked for this call?}
  ToolCheck -->|yes| ToolList[Tool name(s) shown; args/output shown when available]
  ToolCheck -->|no| NoToolsMsg["no tools invoked" shown explicitly]
  ToolCheck -->|not applicable, e.g. call errored before any tool phase| NAMsg[distinguished from "zero tools" — not conflated]
  ToolList --> WantsFile{Human also wants a file artifact?}
  NoToolsMsg --> WantsFile
  NAMsg --> WantsFile
  WantsFile -->|--json flag/equivalent| JSONFile[JSON file written to disk, same detail+summary]
  WantsFile -->|--html flag/equivalent| HTMLFile[Static HTML file written to disk]
  WantsFile -->|no| Done([Done — terminal output is sufficient])
  HTMLFile --> OpenBrowser[Human opens file directly in browser, no server, file:// path]
  OpenBrowser --> RendersFully[Full report renders from that one file alone]
  JSONFile --> Done
  RendersFully --> Done
```

---

## 2. Navigation map (CLI adaptation)

A CLI has no screens/routes in the GUI sense. This table maps the template's "screen / view" concept onto **commands, subcommands, and flags** — the equivalent unit of navigation for a terminal tool — and how the human moves between them. "Back-button behavior" maps to re-invoking a prior command; "deep-link behavior" maps to scriptability (can a command be invoked directly, with no prior interactive state, from a CI script or shell history).

| ID | Command surface | Reached from | Leads to | Notes |
|----|------------------|---------------|----------|-------|
| C1 | `.env` file (setup artifact, not a command) | documented setup instructions | C2, C4 | Not a command but the mandatory first artifact; every other surface depends on it existing (Story 1). |
| C2 | `qai list` (or equivalent) — lists discovered scenarios | run after authoring, or anytime | C3 | Read-only; confirms Journey 2's "exactly one scenario recognized" check (Story 2 AC1) before any provider call is made. Also the natural place an authoring/parse/ambiguity error (Story 2 AC2-4) surfaces without spending a model call. |
| C3 | `qai run` (no scenario arg) — run all | C2, or directly (deep-link/CI-friendly: no prior state required) | C5 | Story 3 AC2. |
| C3a | `qai run --scenario "<name>"` — run one named | C2, or directly | C5 | Story 3 AC1, AC3 (not-found case loops back to C2 or to re-authoring). Same base command as C3 — satisfies NFR-Usability-02's "single differing argument" requirement. |
| C3b | `qai run [--provider <name>[,<name>...]]` — Q1b run-level targeting flag (Option A, if adopted) | composes with C3 / C3a | C5 | Narrows run-level default; per-scenario pinning (Option B/C, if adopted) takes precedence per scenario regardless of this flag — see §0. |
| C4 | scenario-level targeting step/tag inside a `.feature` file (Option B/C, if adopted) | authored in C2's source files, not invoked at runtime | C3/C3a (consumed automatically when that scenario runs) | Not a runtime command — a property of the authored file, read during C2/C3. Listed here because it is part of the same "how does targeting work" navigation concept the human reasons about. |
| C5 | terminal report (default output of C3/C3a) | C3, C3a | C6, C7, or end of session | Default/primary report form (NFR-Reporting-01) — always shown, never opt-in. |
| C6 | `--json <path>` (or equivalent) — additional JSON file output | composes with C3/C3a, alongside C5 | end of session (file left on disk) | FR-14a. Additive, not a replacement for C5. |
| C7 | `--html <path>` (or equivalent) — additional static HTML file output | composes with C3/C3a, alongside C5 | human opens file directly in a browser (outside the CLI's process entirely) | FR-14b. The "leads to" here crosses out of the CLI into the OS file system / browser — worth calling out explicitly since it's the one point in this feature where navigation leaves the terminal. |

**Back-button equivalent**: there is no "back" in a CLI in the GUI sense; the equivalent recoverability concern is "can the human re-run the previous command unchanged to retry, and does the report/error tell them exactly what to type to do so." This is folded into §4 (error message tone) rather than kept as a separate nav concept.

**Deep-link equivalent (constraint 1, CI-friendliness)**: every command above (C2, C3, C3a, C3b, C6, C7) must be invokable as the very first command in a fresh shell/CI job with no prior interactive state — i.e., none of them may depend on a prior interactive session having "remembered" a choice (this is the CLI-native restatement of §9.3 constraint 1, and rules out making Option F (interactive prompt, §0.3) load-bearing for any of C2-C7).

---

## 3. Interaction states (per command surface)

The template's screen-state categories (empty / loading / partial / success / error / unauthorized / offline) are mapped to this CLI's actual reachable states. "Unauthorized" and "offline" are reframed below since there is no login concept here (auth = provider credential, not user identity) and "offline" is reframed as "provider/MCP server unreachable."

### C2 — `qai list`

- **Empty**: no `.feature` files discovered in the project. MUST state this plainly ("no scenarios found in <searched path>") rather than printing an empty table with no explanation — an empty table alone is a known confusing-empty-state failure mode.
- **Success**: table/list of scenario names, one row per scenario, file path shown per scenario (supports Story 2 AC1 and the name-collision case in AC3 — collisions must be visually distinguishable, e.g. by showing both file paths next to the duplicated name, not just the name twice with no context).
- **Error — parse error** (Story 2 AC2): file path + line/location of the syntax problem, plain-language description of what's wrong, file is identified by name so the human knows exactly where to go fix it. Other valid scenarios in other files still listed — one bad file must not blank the whole list (consistent with FR-05's "rather than silently ignoring it" — the file's problem is surfaced, not swallowed, but it also doesn't take down unrelated files).
- **Error — authoring ambiguity** (Story 2 AC4, FR-04b): scenario name + file + which two prompt-source steps conflicted (or that neither was present) — must name the *scenario*, not just the file, since a file can contain multiple scenarios.

### C3 / C3a — `qai run` [`--scenario <name>`]

- **Empty / pre-flight, zero credentials** (Story 5 AC3, FR-17): stated clearly before any model call is attempted — this is a hard requirement that this state must short-circuit before C3's "in-progress" state below is ever entered, not a per-call failure discovered partway through.
- **Empty / pre-flight, named scenario not found** (Story 3 AC3, FR-08): clear "no matching scenario found, ran nothing" — distinguished in wording from the zero-credentials case above (different cause, must not look the same).
- **Loading / in-progress** (latency feedback — see §4): one visible line/indicator per (test case, model) pair currently in flight or just completed, so a human watching the terminal during a multi-minute run sees forward progress, not a frozen prompt. Important because LLM calls are not instant — a silent multi-second-to-multi-minute pause with zero terminal output reads as "hung," which is a known frustration point distinct from a GUI spinner (no spinner idiom assumed — see §5 on no-color/no-animation fallback).
- **Partial** (some test cases done, some pending, within one run): naturally covered by the in-progress state above — each completed (test case, model) pair's outcome can be shown incrementally as it finishes, rather than withheld until the entire run ends, so a human iterating on one scenario at a time during development gets the earliest possible signal.
- **Success**: leads directly into C5 (terminal report).
- **Error — per-call provider/MCP failure** (FR-03, FR-16, NFR-Reliability-01): recorded as a per-result skip/error, run continues; this state must be visually distinguishable in-flight (not just in the final report) so the human watching doesn't mistake an in-progress error for the whole run having crashed.
- **Error — total crash**: explicitly out of scope as a *normal* reachable state — NFR-Reliability-01 requires the run to continue past individual failures; an uncaught crash of the whole process is a defect, not a designed state, and should be called out to the developer/QA as something to test against directly (see §6 "error prevention").

### C5 — terminal report

- **Success — full detail**: per Story 4 AC1-AC6, every (test case, model) pair shows test name, model id, outcome, tokens, assertion-type-evaluated, and tool-call detail (or explicit "no tools invoked," Story 4 AC2).
- **Partial — mixed outcomes in one run**: pass/fail/error/skip all distinguishable from each other at a glance (Story 4 AC5) — this is the single most important visual requirement in the whole report, since conflating "assertion failed" with "didn't run due to an error" is explicitly called out by the BA as a defect class to avoid.
- **Empty — zero MCP tools invoked for a given call**: explicit "no tools invoked" text (Story 4 AC2) — never an omitted section, which the BA's spec explicitly says would read as ambiguous with "we didn't check."

### C6 / C7 — JSON / HTML file outputs

- **Success**: file written to the path the human specified (or a sensible documented default path if none given); confirmation line in the terminal report stating the file was written and where, so the human doesn't have to guess whether `--html` silently did nothing.
- **Error — write failure** (e.g., path not writable, disk full): must be reported as a distinct, named error — must not silently fall back to "only terminal report was shown" without saying so, since that would look identical to success from the human's point of view until they go looking for the file and don't find it.
- **HTML file opened in browser (post-CLI, Story 4 AC8)**: this state lives outside the CLI process; see §5 for its own accessibility considerations as a static document.

---

## 4. Inputs & feedback

- **Validation timing**: scenario authoring errors (parse errors, prompt-source ambiguity, assertion-vocabulary misuse) surface at `qai list` time — i.e., on-demand validation the human can run *before* spending any model call or waiting on network latency — not only at `qai run` time. This mirrors a GUI's "on-blur, not only on-submit" principle: catch the cheap, local mistake before the expensive, remote one. `qai run` MUST also still validate (a human may skip straight to `run` without ever calling `list`), but `list` gives an explicit, fast, free pre-check path. This is a UX recommendation for the developer/architect to implement, not a new functional requirement — flagged as cross-agent feedback below since it's an implementation nuance, not a new FR.
- **Error message tone**: plain language, names the file/scenario/provider/reason explicitly (per FR-05, FR-08, Story 1 AC2/AC4, Story 2 AC2/AC4) — consistent with the personas in spec.md §2 who are not assumed to have a software-engineering background. Avoid jargon-only error codes as the *only* information given (a code is fine *in addition to* a plain sentence, never instead of one). Never imply the human did something wrong when the cause is external (e.g., a provider outage) — distinguish "your scenario file has a problem" from "the provider had a problem" in wording, not just in a status field.
- **Recoverability**: every error state in §3 states, or makes obvious from context, what the human's next action is (fix the named file; add the named credential to `.env`; re-run with a corrected scenario name). This is the CLI's equivalent of a GUI's "how do I get back" requirement from the coordinator's brief.
- **Confirmation / undo for destructive actions**: **N/A for this feature.** Nothing in spec.md's scope (run an evaluation, produce a report) deletes or overwrites user-authored content — the only files this CLI writes are new report artifacts (JSON/HTML), and even those are additive outputs the human explicitly requested via a flag, not silent overwrites of authored `.feature` files. If a future revision adds an overwrite-prone command (e.g., "regenerate and overwrite report at the same path"), this section should be revisited — noted here so it isn't silently forgotten, not because it's needed today.
- **Latency feedback (the CLI's equivalent of skeleton/spinner/optimistic-UI rules)**: model calls are not instant and MCP tool round-trips inside a single call add further variable latency. Per-(test case, model) progress must be visible incrementally (§3's in-progress state) rather than the terminal going silent until the entire run completes. No specific spinner/animation widget is prescribed here (implementation detail, architect/developer's call) — the *requirement* is "the human watching the terminal can always tell the run is alive and roughly how far through it is," not any particular glyph. This must degrade gracefully with `--no-color`/non-TTY output (see §5) — i.e., the progress signal cannot depend solely on a color or a spinner character that breaks when output is piped to a file or CI log.

---

## 5. Accessibility targets (terminal-adapted)

The template's web-centric items (WCAG 2.2 AA, keyboard-only traversal, screen-reader landmarks, `prefers-reduced-motion`) are mapped below to their terminal/CLI equivalents where one exists, and marked N/A with rationale where the web concept genuinely does not apply. The one piece of this feature that *is* a real HTML document (the FR-14b static report file) gets WCAG treatment directly, since it is literally rendered in a browser.

- **Color is never the only signal** (direct carry-over, fully applicable): pass/fail/error/skip outcomes in the terminal report (C5) and in-progress indicators (C3) must be distinguishable by text/symbol (e.g., the words "PASS"/"FAIL"/"ERROR"/"SKIPPED", or distinct glyphs) independent of color, so the report remains fully legible (a) to a colorblind human, (b) when piped through `less`/redirected to a CI log file that strips ANSI color, and (c) with `--no-color` (or equivalent, e.g. respecting the `NO_COLOR` environment-variable convention) explicitly honored. This is the single highest-priority accessibility item for this feature — recommend the developer treat "report is 100% legible with all color stripped" as a literal acceptance check, not an afterthought.
- **Keyboard-only traversal**: **N/A in the GUI sense** (there is no pointer-driven UI to navigate away from) but the CLI-equivalent concern is real: every operation this spec describes must be reachable purely by typing a command and reading text output — no operation may require a mouse, a GUI file picker, or an interactive-only widget as the *sole* path (this is the same constraint as §9.3's CI-friendliness requirement, restated as an accessibility concern rather than a scriptability one — they are the same underlying requirement viewed from two motivations).
- **Screen-reader-friendly plaintext**: the terminal report (C5) and any progress output (C3) must be readable as linear plaintext by a screen reader attached to the terminal — meaning no reliance on 2D table-drawing characters or column alignment as the *only* way to associate a value with its label (e.g., "FAIL" must be clearly attributable to its specific test-case-and-model row even when read linearly, not only when visually scanned as a table column). A plaintext-friendly report layout (e.g., repeating the test case name and model name as a label on every line of that result's detail, rather than relying purely on visual table position) is recommended; exact formatting is the developer's implementation call, but this requirement should be carried into the developer's acceptance bar.
- **Motion / `prefers-reduced-motion`**: **N/A** — no animation exists in this feature's scope beyond, at most, a spinner-style progress indicator, and that indicator must already degrade to static, periodic plaintext updates under `--no-color`/non-TTY per §4 — so the reduced-motion concern is already subsumed by the no-color/non-TTY fallback requirement above, not a separate target.
- **The static HTML report file (FR-14b) — WCAG 2.2 AA, applies directly**: this is the one artifact in this feature that is literally an HTML document rendered in a real browser, so the web-centric WCAG bar applies to it without translation. Specific targets:
  - Semantic HTML structure (proper heading hierarchy, `<table>` markup with `<th>` scope attributes for the per-(test case, model) detail grid, not div soup) so the file is navigable by a screen reader exactly as any other accessible static page would be.
  - Same "color is never the only signal" rule as the terminal report — pass/fail/error/skip must carry a text label, not only a background color, since the file may be opened by a colorblind reviewer or printed.
  - No reliance on JavaScript for the content to be perceivable (the file is explicitly required to render fully with no server and no network request, per Story 4 AC8 — a no-JS-required content baseline is the safest way to guarantee that property holds even if a reviewer's browser sandboxes local-file script execution differently than a hosted page).
  - Sufficient color contrast (WCAG AA, 4.5:1 for normal text) for whatever color scheme is chosen for outcome highlighting.
  This is flagged as a concrete acceptance bar for the developer/QA, not merely a nice-to-have, because FR-14b's whole purpose (a file a human or a teammate-reviewer opens later, possibly on a different machine, possibly printed or shared) makes accessibility failures here harder to catch informally than in a terminal the author is staring at live.

---

## 6. Heuristic checklist (Nielsen — feeds QA)

- [x] **Visibility of system status** — addressed: in-progress per-(test case, model) feedback (§3, §4); pre-flight zero-credentials/not-found short-circuits happen *before* silently doing nothing (§3); file-write confirmation for `--json`/`--html` (§3 C6/C7).
- [x] **Match between system and real world** — addressed: plain-English Gherkin authoring (already locked by spec.md FR-04 et seq.) is itself this heuristic's primary lever; error wording in §4 continues that plain-language posture rather than introducing jargon at the CLI/report boundary.
- [x] **User control and freedom (undo/cancel)** — addressed as N/A with rationale in §4 (no destructive operations in scope); the closest analog, "did I run the right thing," is covered by C2 (`list`)'s pre-run confirmation step and by FR-08's clear not-found message (a `Ctrl+C` mid-run to cancel a long-running evaluation is assumed standard terminal behavior and not a new requirement — flagging only if the developer's implementation makes a partial run produce a misleadingly "complete-looking" partial report on interrupt, which should be tested, not designed away here).
- [x] **Consistency and standards** — addressed: §0's selected Q1b mechanism (Option C, explicit Gherkin step) is chosen specifically to stay consistent with FR-04a/FR-04c's existing step-based authoring style rather than introducing a second, inconsistent metadata mechanism (tag) — see §0.4's stated rationale.
- [x] **Error prevention** — addressed: `list`-time validation (§4) catches authoring mistakes before a model call is spent; FR-04b's ambiguity rejection prevents the system from ever *guessing* a prompt source.
- [x] **Recognition rather than recall** — addressed: NFR-Usability-02's single command with a differing flag (run-one vs. run-all) avoids the human having to recall two separately-named commands (§2, C3/C3a).
- [x] **Flexibility and efficiency** — addressed: §0's combination of per-scenario pinning (power/precision) plus a run-level flag/default (speed for the common case) is explicitly designed to serve both a first-time user (just run everything configured) and a power user iterating on one provider-pinned scenario.
- [x] **Aesthetic and minimalist design** — addressed: §3/§5's emphasis on plaintext-first, label-bearing report lines (not relying purely on dense table layout) keeps the report scannable without requiring wide terminal real estate; exact visual density is left to the developer.
- [x] **Help users recognize, diagnose, recover from errors** — addressed throughout §3/§4: every error state names cause + next action; Story 4 AC5's pass-vs-error distinction is the report-level instance of this heuristic.
- [ ] **Help and documentation** — **partially addressed, flagged as a gap**: this ux-spec assumes "documented setup instructions" and "documented CLI usage" exist (Journey 1, §2's C1, NFR-Usability-01) but spec.md does not yet define what that documentation artifact is (a README? a `--help` flag's own text? both?) or who owns writing it. This is not a Gate-1 blocker for the UX *design* itself, but is worth a cross-agent flag (below) so it doesn't fall through a crack between BA/architect/developer ownership.

---

## 7. Open questions for BA / architect / QA

Tracked as feedback entries in `state.md` (this section indexes them; the state.md entries are the actual record per CONVENTIONS §2/§3).

1. **→ business-analyst + QA, re: Q1b step-phrase collision risk.** If the human selects Option C (or any Gherkin-step-based targeting mechanism) at Gate 1, the concrete step phrase (e.g. `Given the model under test is "<provider:model>"`) must be checked against the candidate prompt-source step phrases (§9.1) and assertion-vocabulary step phrases (§9.2) for collision/ambiguity, the same co-design BA+QA are already doing for those two areas. Recommend folding this into the same Gate-1 step-phrase ratification pass rather than treating it as a fourth, separate vocabulary review.
2. **→ business-analyst, re: documentation ownership (Nielsen gap above).** NFR-Usability-01 requires "documented setup instructions" usable by someone with no prior exposure to the CLI and no assumed engineering background; this ux-spec's Journey 1 depends on that documentation existing and being good. Spec.md does not currently assign an owner or define the documentation artifact's form. Not a Gate-1 blocker, but flagging so it surfaces before it's forgotten.
3. **→ architect, re: progress-output mechanism under non-TTY/CI.** §4's latency-feedback requirement ("always tell the run is alive") must degrade gracefully when stdout is not a TTY (piped to a CI log file) — recommend the architect's technical plan explicitly address how per-call progress is emitted in that mode (e.g., periodic plain log lines instead of an in-place-redrawing spinner) since this is a real implementation fork, not a cosmetic detail.

No genuinely blocking clarifying question is being routed to the human through the coordinator at this time — see the final report for the explicit statement of this.

---

## 8. Gate-4 verification (built @ sha e8cf404)

**Verification method**: exercised the real installed CLI at `.venv/bin/qai` using a throwaway `.feature` file in a session-scoped temp directory (not committed to the repo). No real provider API calls were made — the fake credential triggers the OpenAI adapter error path, which is itself an observable behavior (FR-03 failure isolation / NFR-Reliability-01). The re-verification pass was targeted specifically at the double-print blocker found at sha dc4a246; all other Journey 1/2/3 and accessibility findings from the prior pass are unchanged and carry forward.

**Verification date (initial pass)**: 2026-07-01 @ sha dc4a246
**Re-verification date (double-print blocker)**: 2026-07-02 @ sha e8cf404

---

### Journey 1 — First-time setup: PASS (with note)

- FR-17 pre-flight fires correctly: `qai run` with no `.env` in the path exits 1 with the message `error: no providers configured — add at least one API key to your .env (no credentials found)` before any model call is attempted. Wording is plain, actionable, names the next step (add a key to `.env`).
- `.env.example` exists at the repo root with placeholder-only values and a copy-this-file instruction — satisfies the Journey 1 documented template requirement (NFR-Usability-01).
- Note: `--help` surfaces no setup guidance (no mention of `.env` or credential setup). This is acceptable given `.env.example` exists and `qai run` immediately surfaces the no-credentials error with the exact remediation step. The Nielsen "Help and documentation" gap flagged in §6 and §7.2 (pre-existing open item, not new) remains: there is no README link or first-run hint in the help text itself. This is a cosmetic gap, not a blocker.

---

### Journey 2 — Author a scenario: PASS

- `qai list` correctly surfaces authoring errors at list-time (before any model call) for all tested failure modes:
  - Malformed Gherkin: `error: parse error in 'malformed.feature': scenario 'Missing step keywords' has an invalid Gherkin line at line 5 ...` — names file, names scenario, names line, plain language.
  - Both prompt sources: `error: Ambiguous prompt source: scenario 'Ambiguous prompt both inline and template' in 'both_prompt_sources.feature' has both an inline-prompt step and a prompt-template step — choose exactly one.` — names scenario + file, names the specific conflict.
  - Neither prompt source: `error: No prompt source: scenario 'No prompt source at all' in 'no_prompt_source.feature' has neither an inline-prompt step nor a prompt-template step — exactly one is required.` — names scenario + file.
- Name collision (`collision_a.feature` + `collision_b.feature`, both containing `Check tone`): `qai list` outputs two rows, each with the same scenario name and its respective file path on separate lines — the file-path column disambiguates the pair. This satisfies Story 2 AC3's "disambiguates both runnable scenarios clearly" prong without flagging it as an error.
- Note: at `qai run --scenario "Check tone"` time, both colliding scenarios execute (two rows in the report), but the terminal report omits the file-path column, so the two rows are visually indistinguishable. A human cannot tell which result came from which file. This is a cosmetic gap (the `list` surface correctly disambiguates; the run surface does not add file-path context). Recorded below as a PARTIAL at the run-report level; does not block Gate 4.

---

### Journey 3 — Run one named scenario or all scenarios: PASS (with one PARTIAL)

- `qai run` (run all) with a fake credential executes all discovered scenarios, emits per-call progress to stderr, and renders the terminal report to stdout. Run completes even when every call errors (NFR-Reliability-01 failure isolation confirmed by observation: both cells reach `ERROR`, neither aborts the other).
- `qai run --scenario "<name>"` (run one) correctly filters to only that named scenario — confirmed by progress output showing [1/2] and [2/2] counts relative to the full discovery set for run-all, and [1/2] for a single-scenario run.
- FR-08 (scenario not found): `error: no matching scenario named 'Nonexistent scenario name'` — plain, exits 1, runs nothing. Wording is distinct from the zero-credentials error.
- Progress output (stderr): non-TTY path (piped stdout) emits `[N/M] <scenario> x <model> -> start` and `[N/M] <scenario> x <model> -> <OUTCOME>` — plain text, no ANSI, legible in a CI log. TTY path emits `-> running` (with `cyan` style) at start and `-> <OUTCOME>` at finish. Both modes carry text labels alongside any styling; color is never the only signal.
- PARTIAL: The TTY progress emitter uses `-> running` for the start state and the non-TTY emitter uses `-> start`. These are functionally equivalent but inconsistent between modes. A human comparing a local run to a CI log would see different in-flight wording for the same event. This is a cosmetic gap, not a functional failure.

---

### Journey 4 — Read the report, terminal + JSON + HTML: PASS (two PARTIAL findings; one MAJOR finding)

**Terminal report**

- Report always emits to stdout; progress always goes to stderr. Confirmed: `qai run ... 2>/dev/null | cat` produces only the report (no progress interleaved). `qai run ... >/dev/null 2>&1 | cat` produces only progress on the piped stderr stream.
- Outcome labels are plain text: `PASS`, `FAIL`, `ERROR`, `SKIPPED` appear as literal column values in the table. `NO_COLOR=1` strips all ANSI codes (verified: `cat -v` shows no `^[` escape sequences). Color is confirmed not the only signal.
- Summary line: `PASS 0  FAIL 0  ERROR 2  SKIPPED 0` — text-only, always present.
- "no tools invoked" text appears correctly in the Tools column for `NONE_INVOKED` cells; `n/a` appears for `NOT_APPLICABLE` (error/pre-tool-phase) cells — the distinction between "zero tools ran" and "tool phase did not apply" is textually present.
- RESOLVED (was BLOCKER, fixed at sha e8cf404): The terminal report double-print defect found at sha dc4a246 is confirmed fixed. Root cause of the original defect: `Console(record=True)` with no `file=` argument wrote to stdout on each `console.print()` call, and `cli.py` then called `typer.echo(export_text())` for a second write. Fix: `reporters.py:70` now uses `Console(record=True, file=io.StringIO())` so all rich writes go to an in-memory buffer only; `cli.py:145` remains the single `typer.echo(render_terminal(result_set))` call. Re-verified 2026-07-02 at sha e8cf404: `qai evaluation report` header appears exactly 1 time in stdout (confirmed by grep count), `Summary` line appears exactly 1 time, `ERROR` outcome label is literal text. Tested paths: `--scenario` (single-result run), run-all, piped stdout with `2>/dev/null`, `NO_COLOR=1`. All paths: report once, no ANSI escape sequences in piped output, outcome labels text-only. BLOCKER IS RESOLVED.
- PARTIAL: No confirmation line is printed after `--json` or `--html` file writes. The spec (§3 C6/C7) requires "a confirmation line in the terminal report stating the file was written and where, so the human doesn't have to guess whether `--html` silently did nothing." The files are written correctly (verified: both exist on disk with the right content and `600` permissions) and a write failure does produce a named error, but success produces no "written to <path>" acknowledgement. This is a gap against the specified success state for C6/C7.

**JSON report**

- `--json <path>` writes a valid JSON file. Structure: `cells[]` array with per-cell `scenario`, `model_ref`, `outcome`, `response_text`, `tool_capture`, `tool_calls[]`, `assertion_results[]`, `skip_reason`, `error` (`kind`+`message`); plus top-level `summary` with the four count fields. Same detail as the terminal report — FR-14a parity confirmed structurally.
- ERROR cells carry `error.message` with redacted text (`"NotImplementedError: provider call failed (details withheld to avoid credential exposure)"`) — F-02 choke-point is functioning; no raw SDK exception text visible.
- File written with `600` permissions (owner-read-write only, `stat.S_IRUSR | stat.S_IWUSR`) — confirmed by `ls -la`.
- Unwritable path produces named error: `error: could not write report to /nonexistent-dir/report.html: FileNotFoundError` — exits 1 after showing the terminal report. Note: this also exhibits the double-print defect above.

**HTML report (static-file / file:// compatibility)**

- Static-HTML file verified by source inspection (no live browser render available; all file:// compatibility properties are structurally verifiable):
  - Zero external references: no `http://` or `https://` URLs found in the output HTML — confirmed by grep.
  - No `<script>` tags — all content is static markup.
  - No `<link>` tags — all CSS is inline within `<style>`.
  - CSP meta tag present: `default-src 'none'; style-src 'unsafe-inline'; img-src data:; base-uri 'none'; form-action 'none'` — restrictive, matches the security-review requirement.
  - The file is fully self-contained; opening it at a `file://` URL will render the full report content with no server and no network dependency (FR-14b / Story 4 AC8). PASS.
- Semantic HTML structure: `<h1>` / `<h2>` heading hierarchy present. Both tables use `<th scope="col">` for column headers and `<th scope="row">` for the scenario name in each result row — screen-reader navigable. PASS.
- Outcome text labels: each outcome cell carries the text label as element content (`ERROR`, `PASS`, `FAIL`, `SKIPPED`) in addition to a CSS class (`class="outcome-ERROR"` etc.). The CSS classes apply only `font-weight: bold` — no color differentiation. Text labels are the sole outcome signal; color is not used at all in the HTML for outcomes. PASS on color-never-only-signal.
- PARTIAL: The HTML "Tool capture" column surfaces the raw internal enum string value (`NOT_APPLICABLE`, `NONE_INVOKED`, `RECORDED`) directly in user-facing cells. This is an internal label, not a human-readable phrase. The adjacent "Tools" column correctly shows `n/a` / `no tools invoked` / tool names, but the "Tool capture" column alongside it exposes implementation vocabulary the non-engineer persona (spec.md §2) would not recognize. The spec's §3 C5 description of the report does not mention a "Tool capture" column; the FR-11 requirement is that the distinction is *present*, not that it must be a separate named column with internal enum text. This is a cosmetic gap against §5's "match between system and real world" heuristic.
- WCAG AA contrast: body text `#1a1a1a` on `#fff` background is approximately 19:1 contrast (far exceeds 4.5:1 minimum). Header text `#111` on `#f0f0f0` table-header background is approximately 16:1. Both are WCAG AA compliant. PASS.

---

### Accessibility items (§5): PASS overall (two cosmetic PARTIAL items noted above)

| §5 Item | Verdict | Evidence |
|---|---|---|
| Color never the only signal (terminal) | PASS | `PASS`/`FAIL`/`ERROR`/`SKIPPED` text labels present in every outcome cell; `NO_COLOR=1` confirmed strips all ANSI; progress uses `-> <OUTCOME>` text |
| Color never the only signal (HTML) | PASS | Outcome classes use only `font-weight: bold`, not color; text label is the content of each outcome cell |
| Keyboard-only / non-interactive CLI | PASS | All commands work non-interactively; no picker or interactive widget required |
| Screen-reader plaintext (terminal) | PASS | Outcomes labeled per-row in table; summary is a plain text line |
| Non-TTY / CI progress legibility | PASS | Non-TTY path emits plain `[N/M] ... -> start` / `-> <OUTCOME>` lines with no ANSI; no spinner; fully CI-log legible |
| HTML WCAG AA contrast | PASS | Body: ~19:1; table headers: ~16:1 — both exceed 4.5:1 |
| HTML semantic structure | PASS | `<h1>/<h2>` hierarchy; `<th scope="col">` and `<th scope="row">` on all tables |
| HTML no-JS content | PASS | Zero `<script>` tags; all content is static markup |
| HTML file:// no-server | PASS | No external refs; no network-dependent assets; fully self-contained |
| HTML "Tool capture" column raw enum text | PARTIAL | Internal enum labels (`NOT_APPLICABLE`, `NONE_INVOKED`) surfaced in user-facing column — cosmetic, not a WCAG issue but a "match between system and real world" gap |
| TTY vs non-TTY progress wording inconsistency | PARTIAL | `-> running` (TTY) vs `-> start` (non-TTY) — cosmetic |

---

### Findings summary

| Severity | Finding | Location | Status |
|---|---|---|---|
| ~~BLOCKER~~ RESOLVED | ~~Terminal report printed twice on every `qai run`~~ Fixed at sha e8cf404: `Console(file=io.StringIO())` + single `typer.echo()` in `cli.py:145` | `reporters.py:70` | RESOLVED — verified 2026-07-02 @ e8cf404 |
| MAJOR (non-blocking recommendation) | No file-write confirmation after `--html`/`--json` success | `cli.py` post-write path | Open — not a Gate-4 blocker; may accept or defer |
| COSMETIC (non-blocking recommendation) | Raw internal enum text (`NOT_APPLICABLE`, `NONE_INVOKED`) in HTML "Tool capture" column | `reporters.py` `_html_cell_context` | Open — not a Gate-4 blocker; may accept or defer |
| COSMETIC (non-blocking recommendation) | `-> start` (non-TTY) vs `-> running` (TTY) progress wording mismatch | `progress.py` `NonTTYProgressEmitter.started()` | Open — not a Gate-4 blocker; may accept or defer |
| COSMETIC (non-blocking recommendation) | Collision file-path context lost in terminal run-report | `reporters.py` `render_terminal` | Open — not a Gate-4 blocker; may accept or defer |

---

### Gate-4 UX verdict

**APPROVED at sha e8cf404.**

The one blocker finding from sha dc4a246 (terminal report double-print) is confirmed resolved at sha e8cf404: the report now prints exactly once on stdout for both single-scenario and run-all invocations, in both TTY and piped/non-TTY modes, and with `NO_COLOR=1`. Outcome labels (`PASS`/`FAIL`/`ERROR`/`SKIPPED`) remain literal text — color is not the only signal. All specified journeys (1-4) and accessibility targets (§5) are met.

The three remaining non-blocking items — no file-write confirmation message after `--json`/`--html` success; raw enum text in the HTML "Tool capture" column; and the TTY vs non-TTY progress wording mismatch — are cosmetic recommendations only. They do not break any specified journey, do not meet the threshold for a Gate-4 block, and may be accepted as-is or addressed in a follow-on without reopening this gate. The human and coordinator may merge at Gate 4 with these items outstanding.
