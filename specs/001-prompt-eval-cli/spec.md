# Functional Specification: Prompt Evaluation CLI (qai-evaluator)

**Feature ID**: `001-prompt-eval-cli`
**Owner**: business-analyst
**Version**: 0.5 (draft — ready for Gate 1; model-targeting mechanism (Q1b) resolved)
**Status**: draft
**Created**: 2026-06-28
**Updated**: 2026-06-29

> Functional, not technical. Describes *what* the system does and *why*, never *how*. No tech stack here.

## 1. Problem statement

Teams building LLM-backed features need to verify that their prompts behave correctly across the model providers they use, and — when their application exposes tools to the model via MCP (Model Context Protocol) — that the model is invoking those tools the way the team expects. Today this kind of verification is either done by hand (re-running prompts in a chat UI and eyeballing the output) or with general-purpose eval tools (e.g. promptfoo) that are config-file-driven and do not show which MCP tools were called during a given model response.

This feature exists to give a human (a prompt author / developer integrating an LLM into their product) a CLI that:
- keeps API credentials out of source control by construction,
- lets them author test cases in a plain, readable format and run one test or all of them with a single command,
- produces a report that shows, per prompt and per model, both the pass/fail outcome and which MCP tools were actually invoked during that model call — so the human can catch a misbehaving or under/over-eager MCP server, not just a wrong-looking answer.

It is explicitly **not** a fork of promptfoo; promptfoo is studied only as prior art for UX and report shape (see reference material noted in `state.md`).

Because test cases are authored in plain-English Gherkin rather than a programming language or a config-file dialect, this CLI is usable by people across a range of technical backgrounds, not only professional software engineers (see §2). This has a secondary benefit beyond catching bugs in a specific prompt or MCP server: writing and reading scenarios, and seeing exactly why a scenario passed or failed (including which MCP tools were called and why an assertion did or didn't match), helps a person — of any technical background — build an accurate mental model of how a given prompt actually behaves, i.e. it has a teaching/training value for learning to prompt effectively. This spec treats that as a benefit of the feature as scoped (Stories 1-5), not as a separate use case requiring its own requirements; no functional requirement in §4 exists solely to "teach prompting" as a distinct capability.

## 2. Users & personas

- **Prompt author / developer (primary)** — builds an LLM-backed feature (possibly with MCP tools attached to the model), writes test cases describing expected prompt behavior, runs them locally before shipping a prompt change, and reads the report to decide whether the prompt (and the MCP server it talks to) behaves correctly. This persona spans a range of technical backgrounds, from professional software engineers to people who build with AI assistance ("vibe coders") without deep engineering practice — both are expected users of this CLI, not just the former.
- **Reviewer / teammate (secondary)** — receives or re-runs the report to confirm a prompt change is safe, without necessarily having written the test cases themselves. Like the primary persona, this person may or may not have a software-engineering background.

Neither persona is required to be a professional software engineer — a software-engineering background is not assumed, though it is not excluded either. Both personas are assumed able to follow a documented, one-time setup step to create and fill in a local `.env` file (the CLI's only place for credentials — see Story 1) and to run a command line the CLI's documentation gives them verbatim; this is a teachable, one-time step and is not treated as a skill gate. The authoring format is plain-English Gherkin (Given/When/Then) specifically so that authoring and reading test cases does not require general programming skill — see Story 2. This breadth of audience is also why the CLI is valuable beyond catching prompt bugs: because non-specialists can read and write its scenarios, running and reviewing evaluations is itself a way for someone to learn what makes a prompt (and an MCP tool's behavior) work or fail — see §1.

This spec does not introduce a distinct "trainee/learner" persona with its own user story or acceptance criteria; learning-to-prompt is treated as a benefit that falls out of the primary/secondary personas' use of the tool, not as a separate first-class use case with its own requirements. See §7 Q5 if this assumption needs revisiting.

## 3. User stories (prioritized)

### Story 1 — Configure provider credentials safely (P1)

**As a** prompt author **I want** to put my LLM provider API keys in a local, gitignored `.env` file and have the CLI read them from there **so that** I never risk committing a secret to source control or pasting one into a test file.

**Why this priority**: This is a hard, non-negotiable safety requirement called out explicitly by the human; every other story depends on credentials being available to the CLI, and the spec must make the "never hardcoded" rule testable from day one.

**Independent test**: With a `.env` file present containing one valid provider key and no keys hardcoded anywhere else in the repo, the human can run the CLI and see it successfully call that provider. With `.env` absent (or missing a given provider's key), the CLI clearly reports that provider as unavailable rather than failing silently or asking the user to type a key into a prompt.

**Acceptance criteria**:
1. **Given** a `.env` file with a valid API key for Provider X, **When** the human runs an evaluation that includes a test case targeting Provider X, **Then** the CLI uses the key from `.env` to call Provider X and does not display the key value anywhere in its output (terminal or report).
2. **Given** no `.env` file (or a `.env` missing the key for Provider Y), **When** the human runs an evaluation that includes a test case targeting Provider Y, **Then** the CLI reports that test case as not run / skipped with a clear reason ("no credentials configured for Provider Y") rather than crashing or silently omitting it from the report.
3. **Given** the repository at any commit, **When** the repository's tracked files are searched for secret-shaped strings (API keys, tokens), **Then** none are found in code, fixture, or spec files — only `.env` (which is gitignored) may contain real credential values.
4. **Given** the CLI encounters an authentication error from a provider (e.g., invalid/expired key), **When** it reports the result for that test case, **Then** the report states the cause (authentication failure) without ever echoing the key value used.

### Story 2 — Author a test case as a readable scenario file (P2)

**As a** prompt author **I want** to write a test case in a Cucumber/Gherkin `.feature` file using plain Given/When/Then language **so that** the test case is easy to read, easy to review in a pull request, and does not require me to learn a new config-file dialect.

**Why this priority**: This is the "easier to use" improvement the human called out by name; it is the foundation for stories 3 and 4 (you cannot run or report on a test case that doesn't exist yet).

**Prompt source — two supported modes, author's choice per scenario**: A scenario MAY supply the prompt under test in either of two ways, chosen by the author for that scenario:
- **Inline mode**: the prompt text is written directly in the scenario's Given/When steps.
- **Template-file mode**: the scenario references an external prompt template file, with variables in that file substituted from values the scenario supplies.

A scenario MUST use exactly one of these two modes — never both, never neither. See FR-04a/FR-04b and §7 Q1a / §9 for the disambiguation requirement and its Gate-1 status.

**Independent test**: The human can create a single `.feature` file containing one named scenario, point the CLI at the project, and see that scenario recognized as exactly one runnable test case (confirmed via Story 3's listing/selection behavior) before any provider call is made.

**Acceptance criteria**:
1. **Given** a `.feature` file containing one scenario with a name, **When** the human asks the CLI to list available test cases, **Then** that scenario's name appears exactly once in the list.
2. **Given** a `.feature` file with invalid Gherkin syntax, **When** the human runs the CLI, **Then** the CLI reports a clear parse error identifying the file and the problem, and does not silently skip the file.
3. **Given** two `.feature` files each containing a scenario with the same name, **When** the human runs the CLI, **Then** the CLI either disambiguates both runnable scenarios clearly in its output or flags the name collision as an error — it does not silently run only one of them.
4. **Given** a scenario whose prompt source is ambiguous (e.g., it contains both an inline-prompt step and a prompt-template-file step, or neither), **When** the human runs the CLI (or asks it to list/validate test cases), **Then** the CLI reports a clear authoring error naming the scenario and the conflicting/missing step, rather than guessing which prompt source was intended or silently picking one. *(Gate-1 review item: the exact step phrases that distinguish "inline prompt" from "prompt-template-file" mode are not yet ratified — see §7 Q1a and §9.)*

### Story 3 — Run one named test case or all test cases in one command (P2)

**As a** prompt author **I want** to invoke the CLI once and either run a single test case I name, or run every test case in the project **so that** I can iterate quickly on one prompt during development and still get full coverage before committing.

**Why this priority**: This is the second half of the "easier to use" improvement; without it, the Gherkin authoring format (Story 2) would not by itself save the user any time.

**Independent test**: With at least two `.feature` scenarios present, the human can run a command that executes only the scenario they name (confirmed by the report containing exactly one result), and a separate command that executes all scenarios (confirmed by the report containing one result per scenario).

**Acceptance criteria**:
1. **Given** a project with three test scenarios named A, B, C, **When** the human runs the CLI naming scenario B, **Then** only scenario B is executed and reported on.
2. **Given** the same project, **When** the human runs the CLI with no scenario name specified (or an explicit "run all" instruction), **Then** all three scenarios are executed and reported on.
3. **Given** the human names a scenario that does not exist in any `.feature` file, **When** they run the CLI, **Then** the CLI reports that no matching scenario was found and runs nothing, rather than silently running all scenarios or exiting with no message.
4. **Given** a scenario is tagged (per Gherkin tag convention), **When** the human runs the CLI specifying that tag instead of a literal scenario name, **Then** every scenario carrying that tag is executed and reported on. NEEDS-CLARIFICATION: see §7 Q2 — whether tag-based selection is in scope for v1, or scenario-name selection alone is sufficient, is still open (non-blocking).

### Story 4 — Read a human-readable report that includes MCP tool-call visibility (P1)

**As a** prompt author **I want** a report that shows, for every prompt-and-model combination tested, whether it passed or failed and which MCP tools (if any) were invoked while producing that response **so that** I can tell apart a prompt-wording problem from an MCP-server behavior problem, something existing tools like promptfoo do not show me.

**Why this priority**: This is the "reporting" improvement and the one genuinely new capability (beyond what promptfoo already does) the human asked for; it is the payoff of running the evaluation at all.

**Independent test**: Run one test case against one model that has at least one MCP tool available to it, where the test case is expected to trigger a tool call. The report, viewed in isolation, shows the test case name, the model, the pass/fail outcome, and a list of the MCP tool(s) invoked during that model call (with enough detail to know whether the right tool, or the wrong tool, or no tool, was called).

**Acceptance criteria**:
1. **Given** a completed evaluation run involving N test cases against M configured models, **When** the human opens the report, **Then** they can see, for every (test case, model) pair attempted, at minimum: the test case name, the model identifier, the pass/fail/error outcome, the consumed tokens, and (if applicable) the list of MCP tool names invoked during that specific model call.
2. **Given** a model call during which zero MCP tools were invoked, **When** the human views that result in the report, **Then** the report explicitly shows "no tools invoked" rather than omitting the tool-call section entirely (so absence of a tool call is visibly confirmed, not ambiguous with "we didn't check").
3. **Given** a model call during which one or more MCP tools were invoked, **When** the human views that result, **Then** the report shows each tool call's tool name and is able to show its input arguments and result/output, so the human can validate the MCP server's behavior, not merely confirm that "a tool was called."
4. **Given** an evaluation covering multiple test cases and multiple models, **When** the human views the report as a whole, **Then** they can see an overall summary (e.g., totals of passed/failed/errored) in addition to the per-(test case, model) detail — mirroring the "summary of prompt-vs-model results" the human asked for.
5. **Given** a test case fails (assertion not met) but the model call itself succeeded, **When** the human views the result, **Then** the report distinguishes "ran, but assertion failed" from "did not run due to an error" (e.g., provider error, missing credentials, MCP server unreachable) — these are different outcomes and must not look identical in the report.
6. **Given** a scenario whose `Then` step expresses its pass/fail expectation using one of the fixed assertion vocabulary's step phrases (text-contains/regex, JSON-schema match, or tool-call assertion — see FR-04c and §9), **When** the evaluation runs, **Then** the report shows which assertion type was evaluated and whether it passed, so the human can tell a text-matching failure apart from a schema-mismatch failure apart from a wrong/missing tool-call failure.
7. **Given** a completed evaluation run, **When** the human asks the CLI to also produce file-based report output, **Then** the CLI writes a JSON file and/or a static HTML file (FR-14a, FR-14b) to disk, each containing the same per-(test case, model) detail and overall summary as the terminal report, and the terminal report is still shown by default — the file outputs are additional, not a replacement for the terminal report.
8. **Given** the static HTML report file produced per FR-14b, **When** the human opens it directly in a web browser from their local filesystem (no server running, no network request involved), **Then** it renders the full report (per-(test case, model) detail, MCP tool-call detail, and overall summary) using only that one file — confirming it is a self-contained local file, not a client for a hosted viewing service.

### Story 5 — Test against whichever providers I have configured (P3)

**As a** prompt author **I want** "run against all available models" to mean all the providers/models I've supplied credentials for in `.env`, not every model that exists in the world **so that** the CLI's "test all models" behavior matches what I can actually afford and have access to.

**Why this priority**: This is the "models" clarification the human pre-answered; it shapes the run-all behavior but is lower priority than the core authoring/run/report loop since it is a configuration detail, not a new capability.

**Independent test**: With `.env` containing credentials for exactly two of the providers the CLI supports, running an evaluation in "all models" mode produces results only for those two providers — never for a provider the human has no key for, and never an error demanding keys for providers not in use.

**Acceptance criteria**:
1. **Given** `.env` contains valid credentials for Provider X and Provider Y only, **When** the human runs an evaluation in "test against all models" mode, **Then** the report contains results only for Provider X and Provider Y.
2. **Given** `.env` contains credentials for Provider X only, and a test case explicitly names Provider Z (for which no credentials exist), **When** the human runs that specific test case, **Then** the CLI reports that Provider Z could not be tested (missing credentials) rather than silently dropping it from the report or crashing the whole run.
3. **Given** the human has not configured any provider credentials at all, **When** they attempt to run any evaluation, **Then** the CLI clearly states that no providers are configured and does not proceed to attempt any model call.

## 4. Functional requirements

| ID | Requirement | Source story | Notes |
|----|-------------|--------------|-------|
| FR-01 | The system MUST read provider API credentials only from a local `.env` file (or equivalent environment-variable source) and MUST NOT require or accept credentials typed into a prompt, a `.feature` file, a config file, or any command-line argument. | Story 1 | Security-critical; see §5 NFR-Security. |
| FR-02 | The system MUST NOT print, log, or include any credential value in terminal output, error messages, or the generated report. | Story 1 | |
| FR-03 | The system MUST treat a missing credential for a given provider as a per-test-case "skipped / not run, reason: missing credentials" outcome, not a fatal crash of the whole run. | Story 1, Story 5 | |
| FR-04 | The system MUST allow a human to author a test case as a Cucumber/Gherkin `.feature` file. | Story 2 | Resolved (Q1a). |
| FR-04a | A scenario MUST be able to supply its prompt under test either (i) as inline text written directly in the scenario's Given/When steps, or (ii) as a reference to an external prompt template file with variables substituted from values supplied by the scenario. Both modes MUST be supported; the author chooses per scenario. | Story 2 | Resolved (Q1a). |
| FR-04b | The authoring format MUST make it unambiguous, for any given scenario, which of the two prompt-source modes (FR-04a) is in use — e.g., via a distinct step phrase for "the prompt template is `<file>`" versus "the prompt is: `<text>`" — and the system MUST reject (with a clear authoring error) a scenario that uses both modes at once or neither. | Story 2 | **Gate-1 review item** (BA + QA co-owned): the concrete step-phrase wording is not yet ratified — see §9. The *requirement that disambiguation exists* is locked; the *wording* is not. |
| FR-04c | The system MUST provide a fixed, documented Given/When/Then assertion vocabulary for expressing a scenario's pass/fail expectation, covering at minimum three categories: (i) text-contains and regex matching against the model's response, (ii) JSON-schema match against the model's response, (iii) tool-call assertions (e.g., "tool X was called", optionally with expected arguments) against the MCP tool-call trace for that model call. | Story 2, Story 4 | Resolved as a requirement (Q1c). **Gate-1 review item** (BA + QA co-owned): the concrete step-phrase list is a candidate set, not final — see §9. |
| FR-05 | The system MUST report a clear, file-and-location-identified parse error for a malformed `.feature` file rather than silently ignoring it. | Story 2 | |
| FR-06 | The system MUST allow a human to run exactly one named test case in a single invocation. | Story 3 | "Named" = scenario name at minimum; tag-based selection pending Q2 (separate, non-blocking — see §7). |
| FR-07 | The system MUST allow a human to run all discovered test cases in a single invocation. | Story 3 | |
| FR-08 | The system MUST report an explicit "no matching test case found" outcome (and run nothing) when the human names a test case that does not exist, rather than defaulting to running all test cases. | Story 3 | |
| FR-09 | The system MUST produce a human-readable report after an evaluation run that includes, at minimum, per (test case, model): the test case name, the model identifier, and a pass/fail/error/skipped outcome. | Story 4 | |
| FR-10 | The system MUST record, for every model call made during an evaluation, the list of MCP tool calls (if any) invoked during that call, including each invoked tool's name. | Story 4 | The genuinely new capability vs. promptfoo. |
| FR-11 | The system MUST distinguish, in the report, "zero tools invoked" from "tool invocation was not recorded / not applicable" so the human is never left guessing whether tool-call data exists for that result. | Story 4 | |
| FR-12 | The report MUST show, for each invoked MCP tool call, at least the tool name; it SHOULD show the call's input arguments and output/result when available, so the human can validate MCP server behavior, not just confirm a call happened. | Story 4 | "SHOULD" reflects that some MCP transports may not expose full call detail; exact minimum is a candidate for architect-level discovery. |
| FR-13 | The system MUST produce an overall run summary (totals by outcome) in addition to per-(test case, model) detail. | Story 4 | |
| FR-14 | The report MUST distinguish "assertion failed" (model responded, but the response did not meet the test case's expectation) from "did not run" (provider error, missing credentials, MCP server unreachable, etc.) as visibly different outcomes. | Story 4 | |
| FR-14a | In addition to the terminal report (NFR-Reporting-01), the system MUST be able to produce the same evaluation-run report as a JSON file, written to disk, containing at minimum the same per-(test case, model) detail and overall summary required by FR-09 through FR-14. | Story 4 | Resolved (Q3). Terminal output remains the default/primary report form; the JSON file is an additional, not a replacement, output. |
| FR-14b | In addition to the terminal report (NFR-Reporting-01), the system MUST be able to produce the same evaluation-run report as a single static HTML file, written to disk, that a human can open directly in a web browser without any server, network service, or separate "view" command/process running. | Story 4 | Resolved (Q3). This is a file the CLI writes locally — distinct from, and not a reopening of, the hosted/web report-viewer or any server component, which remains out of scope for this feature (see §6) and is tracked separately as backlog feature `003-hosted-report-viewer`. |
| FR-15 | The system MUST determine the set of providers/models *eligible* to be exercised under "run against all models" solely from which provider credentials are present and valid in `.env` at run time — credential presence governs eligibility, not the separate question of run-time selection/targeting (see FR-18). When neither a per-scenario targeting step (FR-18a) nor a run-level targeting flag (FR-18b) applies, this eligible set is also the set the system actually exercises — i.e., FR-15's "all configured providers" is the default floor described in FR-18. | Story 5 | Resolved — scope is credential availability only; also serves as FR-18's default floor. |
| FR-16 | When a test case explicitly names a provider/model for which no credentials are configured, the system MUST report that specific test case as not-run (missing credentials) without aborting the rest of the evaluation run. | Story 5 | |
| FR-17 | When zero provider credentials are configured, the system MUST state this clearly before attempting any model call, rather than attempting calls and failing on each one individually. | Story 5 | |
| FR-18 | The system MUST provide a mechanism by which a human, for a given evaluation run, selects/targets which of the available (credentialed) providers/models that run will exercise. **Resolved (Q1b)**: this mechanism is the combination of FR-18a (per-scenario targeting step) and FR-18b (run-level targeting flag), with FR-15's all-configured-providers set as the default floor when neither applies. Precedence, when more than one could apply to a given scenario: (1) if the scenario carries one or more FR-18a targeting steps, those providers/models are exercised for that scenario, regardless of any FR-18b flag passed for the run; (2) otherwise, if the run was invoked with an FR-18b flag, that flag's named provider(s)/model(s) are exercised for that scenario; (3) otherwise, FR-15's full set of configured-and-credentialed providers/models is exercised for that scenario. | Story 5 | **Resolved 2026-06-29 (Q1b, human: "Agreed. C + A combination.")**. Supersedes the prior open status; see §7 Q1b and §9.3. |
| FR-18a | The authoring format MUST provide a per-scenario Gherkin step (analogous in style to FR-04a's prompt-source steps and FR-04c's assertion steps) that lets the scenario author explicitly pin which provider(s)/model(s) that specific scenario is exercised against, repeatable on one scenario to pin more than one provider/model. A scenario that does not include this step is provider-agnostic and falls through to FR-18b/FR-15. | Story 5 | New (Q1b, Option C). Concrete step-phrase wording is a Gate-1 wording item co-owned by BA + QA — see §9.4 (not the same as the *existence* of the step, which is locked here). |
| FR-18b | The system MUST provide a run-level command-line flag that lets a human, at invocation time, narrow which of the available (credentialed) providers/models a given run exercises for every scenario that does not itself carry an FR-18a per-scenario targeting step. This flag MUST be usable non-interactively in a single command line (no required interactive prompt) and MUST compose with both "run one named test case" and "run all" (Story 3). | Story 5 | New (Q1b, Option A). Concrete flag name/syntax is an architect/developer-level detail, not prescribed here. |
| FR-19 | Whatever selection/targeting mechanism FR-18 resolves to MUST NOT require or accept a credential/secret value as part of the selection itself (selection identifies *which* provider/model, never *how to authenticate* to it — that remains FR-01's job). | Story 5 | **Reconfirmed against the resolved FR-18 design**: neither FR-18a's step argument nor FR-18b's flag value carries or accepts a credential — both take a provider/model *name* only (e.g. `openai:gpt-5`, `anthropic`); authentication remains exclusively `.env`'s job (FR-01). See §9.3 constraint 2. |

## 5. Non-functional expectations (functional view)

- **NFR-Security-01 (hard requirement)**: No API key, token, or other secret value MUST ever appear in: source code, `.feature` files, the spec or any other tracked documentation, test fixtures, CLI output, or the generated report — under any run condition, including error paths. This is testable by (a) static secret-scanning of every tracked file at every commit, and (b) inspecting CLI/report output after a deliberately-triggered authentication failure to confirm no key fragment leaks into the error message.
- **NFR-Usability-01**: A human with no prior exposure to this CLI — and no assumed professional software-engineering background — must be able to (a) follow the CLI's documented setup instructions to create and fill in a `.env` file, and (b) author one valid test case and successfully run it (single named test case), within a short, clearly documented number of steps. Gherkin syntax familiarity from other Cucumber-based tools is a bonus, not a prerequisite — the documented steps must be self-contained for someone who has never seen Gherkin before.
- **NFR-Usability-02**: Running "all test cases" and running "one named test case" must be invokable from the same command with a single differing argument/flag — not two unrelated commands the human has to remember separately.
- **NFR-Reporting-01**: The report must be readable directly in a terminal without requiring the human to open a separate viewer application (promptfoo requires a separate `view` step/web UI for its richest report; this CLI's report should be consumable without that extra step, at minimum in a summarized form). The terminal report is the default/primary report form. In addition, the system MUST be able to produce a JSON file and a static HTML file containing the same report content (FR-14a, FR-14b) — these are additional output forms, not a replacement for the terminal report, and the HTML file is a local artifact the human opens directly in a browser, with no server or hosted-viewer component involved (see §6).
- **NFR-Reliability-01**: A failure calling one provider/model (timeout, auth error, rate limit, MCP server unreachable) must not abort evaluation of the remaining test cases/models in the same run; it must be recorded as a per-result error and the run must continue.

## 6. Out of scope

- Red-teaming / adversarial prompt security scanning (promptfoo's red-team feature set) — this feature is about correctness/behavior evaluation, not vulnerability scanning.
- A hosted/web report viewer or any server component — scope is a local CLI and the report it produces. The report's terminal form (default/primary) and its additional JSON-file and static-HTML-file forms (FR-14a, FR-14b) are all local artifacts produced by the CLI with no server, network service, or "view" process involved. A hosted viewing service that serves these reports over a network is explicitly out of scope for this feature regardless of report file format, and is tracked separately as backlog feature `003-hosted-report-viewer` (see `specs/003-hosted-report-viewer/state.md`).
- Authoring or running MCP servers themselves — this feature consumes/observes MCP tool calls made by a model under test; it does not build or host MCP servers.
- Automatic discovery or enumeration of "every model that exists" from a provider's catalog API — per Story 5, scope is bounded by configured credentials, not provider catalogs.
- Any non-Gherkin test-authoring format (e.g., YAML config files in the promptfoo style) as an alternative authoring path — Gherkin `.feature` files are the only authoring format in scope for this feature.
- Team/multi-user sharing of reports, history storage, or trend-over-time dashboards.

## 7. Open questions / NEEDS-CLARIFICATION

| # | Question | Asked of | Status |
|---|----------|----------|--------|
| Q1a | *(resolved 2026-06-29)* Where does the prompt text/template under test come from? | human | **resolved** — both inline and template-file modes supported, author's choice per scenario (FR-04a). Step-phrase wording for disambiguation is a Gate-1 review item co-owned by BA + QA (FR-04b, §9), not a locked decision. |
| Q1b | *(resolved 2026-06-29)* How does a scenario / run say which provider(s)/model(s) to target for a given evaluation run? | human | **resolved — human: "Agreed. C + A combination."** Confirms the ux-engineer's recommended combination (ux-spec.md §0.3/§0.4): **Option C**, an explicit per-scenario Gherkin step for provider/model pinning (FR-18a), **plus Option A**, a run-level CLI flag for a narrower run-level default (FR-18b), **plus** Story 5's existing all-configured-providers set (FR-15) as the default floor when neither applies. Precedence is FR-18a (per-scenario) > FR-18b (run-level flag) > FR-15 (floor) — see FR-18. The *existence and design* of the mechanism is locked; the *concrete step-phrase wording* for FR-18a is a Gate-1 wording item folded into the same BA+QA ratification pass as §9.1/§9.2 — see §9.4. |
| Q1c | *(resolved 2026-06-29)* How does a scenario express its pass/fail expectation (the assertion)? | human | **resolved** — a fixed Given/When/Then assertion vocabulary, covering at minimum text-contains/regex, JSON-schema match, and tool-call assertions (FR-04c). Concrete step-phrase list is a Gate-1 review item co-owned by BA + QA (§9), not yet final. |
| Q2 | Is tag-based scenario selection (Cucumber `@tag` filtering, in addition to selecting by exact scenario name) required for v1, or is "run by exact scenario name" or "run all" sufficient for v1? | human | open — non-blocking (default assumption if unanswered: scenario-name + run-all only; tags deferred) |
| Q3 | *(resolved 2026-06-29)* Is a non-terminal report output (e.g., a saved file the human can open later or share with a teammate) required, or is terminal-only output sufficient for v1? | human | **resolved** — human requires both a JSON file and a static HTML file as additional report outputs, in addition to (not instead of) the terminal report, which remains the default/primary form (FR-14a, FR-14b, NFR-Reporting-01, Story 4 AC7/AC8). The HTML file is a local file the CLI writes to disk and the human opens directly in a browser — it is not a hosted/web viewer or server component; that remains out of scope (§6) and is tracked separately as backlog feature `003-hosted-report-viewer`. |
| Q4 | For MCP tool-call detail in the report (FR-12), is showing the tool name alone sufficient for v1, or must input arguments and output/result be shown for every call from day one? | human | open — non-blocking (default assumption if unanswered: tool name is MUST, arguments/output are SHOULD/stretch for v1) |
| Q5 | *(resolved 2026-06-29)* Is "training people how to prompt" meant as a first-class use case this feature must explicitly serve (e.g., a distinct learner persona with its own story/acceptance criteria, or a feature like guided explanations/tutorials), or is it a benefit/value statement that falls out of the existing personas using a plain-English, BDD-authored tool (no new FRs)? | human | **resolved (confirmed by human)** — "It is a bennefit/value" [sic]. Confirms the v0.3 default assumption exactly as written: value statement only, framing in §1/§2; no new persona, story, or FR added. |

## 8. Glossary

- **Test case / scenario**: A single named Gherkin scenario describing one prompt-behavior expectation, authored in a `.feature` file.
- **Provider**: An LLM vendor/API (e.g., OpenAI, Anthropic, Google) the CLI can call, identified by which credential is present in `.env`.
- **Model**: A specific model offered by a provider (e.g., a particular OpenAI or Anthropic model name) that a test case is run against.
- **MCP (Model Context Protocol)**: A protocol that lets a model call external "tools" exposed by a server during a single model call/response.
- **MCP tool call**: One invocation of a specific MCP tool, made by the model during a single model call, that this feature's report must surface.
- **Evaluation run**: One invocation of the CLI that executes either one named test case or all discovered test cases, across all applicable configured providers/models, and produces one report.
- **Report**: The human-readable output of an evaluation run, showing per-(test case, model) outcomes, MCP tool-call detail, and an overall summary. Produced in terminal form by default (NFR-Reporting-01) and additionally available as a JSON file and/or a static HTML file written to disk (FR-14a, FR-14b) — both are local files produced by the CLI, not a hosted/web service (see Static HTML report file, below, and §6).
- **Static HTML report file**: A single self-contained HTML file the CLI writes to disk for one evaluation run, openable directly in a web browser from the local filesystem with no server, network request, or separate "view" process involved (FR-14b). Distinct from the hosted/web report viewer concept, which is out of scope for this feature (§6) and tracked separately as backlog feature `003-hosted-report-viewer`.
- **Inline prompt mode**: A scenario's prompt source mode where the prompt text under test is written directly in the scenario's Given/When steps.
- **Prompt template file**: An external file containing prompt text with variable placeholders, referenced by a scenario in template-file mode; the scenario supplies the values substituted into those placeholders at run time.
- **Assertion vocabulary**: The fixed, documented set of Given/When/Then step phrases a scenario may use to express its pass/fail expectation (Then step), covering text-contains/regex, JSON-schema match, and tool-call assertion categories at minimum.
- **Provider/model targeting**: The mechanism (resolved — see §7 Q1b, FR-18) by which a human selects which available, credentialed provider(s)/model(s) a given evaluation run will exercise. Composed of two parts plus a default floor: a per-scenario targeting step (FR-18a, "Option C") that pins one or more specific scenarios to specific provider(s)/model(s); a run-level CLI flag (FR-18b, "Option A") that narrows the default for scenarios that don't carry a per-scenario step; and FR-15's all-configured-providers set as the floor when neither applies. Distinct from credential *availability* (FR-01/FR-15), which only governs eligibility, not selection.

## 9. Gate-1 review items (BA + QA + ux-engineer + human)

These items are flagged throughout this spec as not-yet-final. They do not block downstream technical discovery, but they must be ratified at Gate 1 before being treated as locked.

### 9.1 Prompt-source disambiguation step phrases (Q1a / FR-04b) — co-owned by BA + QA

The requirement (a scenario must unambiguously declare inline vs. template-file mode) is locked. The wording is not. Candidate sketches, for Gate-1 discussion only:

- Inline mode candidate: `Given the prompt is:` (followed by a doc-string/multiline block), or `When I send the prompt "<text>"`.
- Template-file mode candidate: `Given the prompt template is "<path/to/file>"` plus `And the template variable "<name>" is "<value>"` (repeatable), or a single step `Given the prompt template "<path>" with variables: <data table>`.
- Either way, the two modes must be lexically distinct steps (different step keywords/phrases), not the same step with an inferred type, so a parser can detect "both present" or "neither present" without ambiguity.

### 9.2 Assertion vocabulary step phrases (Q1c / FR-04c) — co-owned by BA + QA

The requirement (a fixed vocabulary exists, covering the three categories below) is locked. The step-phrase list is not. Candidate sketches, modeled on promptfoo's assertion *categories* (studied read-only in `/Users/karinapedroza/promptfoo/site/docs/configuration/expected-outputs/`, no code copied) for Gate-1 discussion only:

- **Text-contains / regex** (promptfoo categories: `contains`, `icontains`, `equals`, `regex`): candidate — `Then the response should contain "<text>"`, `Then the response should match the pattern "<regex>"`.
- **JSON-schema match** (promptfoo category: `is-json` / schema-bearing `json` assertions): candidate — `Then the response should be valid JSON matching schema "<path/to/schema.json>"`.
- **Tool-call assertions** (promptfoo categories: `is-valid-openai-tools-call`, `tool-call-f1`, `trajectory:tool-used`): candidate — `Then the tool "<tool-name>" should have been called`, optionally `And the tool "<tool-name>" should have been called with arguments matching "<...>"`, and a negative form `Then no tool should have been called`.
- QA to confirm these compose cleanly with Cucumber's existing Given/When/Then parsing and don't collide with the prompt-source steps in 9.1.

### 9.3 Feasibility constraints on provider/model targeting (Q1b / FR-18) — verified against the resolved C+A design

The human found promptfoo's global `providers:` config-file approach unsatisfying (reason unstated). These constraints originally bounded the ux-engineer's option-design space; Q1b is now resolved (FR-18, FR-18a, FR-18b: per-scenario step "Option C" + run-level flag "Option A" + FR-15 floor). Each constraint is re-verified below against that locked design, per the ux-spec.md §0.2/§0.3 per-option scoring the ux-engineer already produced:

1. **Must remain scriptable / CI-friendly.** ✅ Satisfied. Both FR-18a (a step is static text in a `.feature` file, requires no runtime interaction) and FR-18b (a CLI flag) are invokable non-interactively in a single command line. Neither mechanism depends on an interactive prompt (Option F) being present at all; this design does not include Option F.
2. **Must not require secrets in the selection mechanism itself.** ✅ Satisfied. FR-19 reconfirms this explicitly: FR-18a's step argument and FR-18b's flag value are both provider/model *names* (e.g. `openai:gpt-5`), never credential values; `.env` (FR-01) remains the sole credential source.
3. **Must compose with both "run one named test case" and "run all" (Story 3).** ✅ Satisfied. FR-18a is a property of the scenario itself, so it applies identically whether that scenario is selected alone or as part of "run all." FR-18b is a flag on the same `run` command used for both Story 3 paths (consistent with NFR-Usability-02's "single command, differing argument" shape).
4. **Must respect per-scenario provider/model needs, not just run-level defaults.** ✅ Satisfied — this is FR-18a's entire purpose. A scenario that needs a specific provider deliberately (e.g., "OpenAI-only because it tests an OpenAI-specific tool format") states so directly in the scenario; a provider-agnostic scenario omits the step and falls through to FR-18b/FR-15. No scenario is forced to hardcode a provider it doesn't care about.
5. **Must remain legible to a reviewer reading a `.feature` file in a pull request.** ✅ Satisfied, and is in fact this design's strongest point per the ux-engineer's own scoring (ux-spec.md §0.3, Option C row): the per-scenario targeting step (FR-18a) is checked into the same file a reviewer is already reading, in the same Given/When/Then voice as the rest of the scenario — no separate config file or undocumented flag needs to be inspected to know which providers a *pinned* scenario targets. The one residual gap this constraint flags: a scenario that relies on FR-18b's run-level flag (rather than FR-18a) for its provider set is, by construction, not self-describing from the `.feature` file alone — the reviewer must also know what flag the run was invoked with. This is accepted as a deliberate trade-off, not a defect: FR-18b exists precisely for the common, ad-hoc "let me sweep a subset right now without editing any file" case (per ux-spec.md §0.4), and any scenario with a hard, reviewable provider requirement is expected to use FR-18a, not rely on FR-18b. No further spec change is needed to close this gap; it is a property of the floor/override design itself.

No tension was found between the locked C+A design and any of the five constraints. All five are satisfied directly by FR-18a, FR-18b, or their combination with FR-15's floor.

### 9.4 Provider/model-targeting step phrase (Q1b / FR-18a) — co-owned by BA + QA

The *requirement* that FR-18a's per-scenario targeting mechanism is a Gherkin step (not a tag, not a config-file entry) is locked by FR-18a. The concrete step-phrase wording is not yet final — it joins §9.1 and §9.2 as a Gate-1 step-phrase ratification item co-owned by BA + QA, the same treatment already given to the prompt-source steps and the assertion-vocabulary steps, rather than becoming a separate fourth review track.

**Candidate sketch** (for Gate-1 discussion only, per the ux-engineer's option design in ux-spec.md §0.3 Option C): `Given the model under test is "<provider:model>"`, repeatable on one scenario (e.g. via an additional `And the model under test is "<provider:model>"` step) to pin more than one provider/model to the same scenario.

**Collision/ambiguity check against §9.1 and §9.2 (raised by ux-engineer, state.md "Open feedback" and ux-spec.md §7 item 1) — performed now, not carved out:**

- The candidate's subject noun phrase is "the model under test." Every §9.1 candidate's subject is "the prompt," "the prompt template," or "the template variable"; every §9.2 candidate's subject is "the response" or "the tool" (or "no tool"). None of these six subject phrases overlaps with "the model under test," and none is a substring or superstring of it.
- Both `Given the model under test is "..."` (this candidate) and `Given the prompt is:` / `Given the prompt template is "..."` (§9.1) share only the Gherkin keyword `Given` and the leading article "the" — not enough shared text for a Cucumber-style regex/expression step matcher to treat them as the same step or to match the same literal scenario text against two different step definitions. The candidate is a `Given` step entirely about which model is exercised; §9.2's candidates are all `Then`/`And` steps entirely about evaluating the response or tool trace. There is no realistic literal scenario line that both a §9.1, a §9.2, and this §9.4 candidate could each plausibly match.
- **Conclusion: the candidate phrase is lexically distinct from every §9.1 and §9.2 candidate.** This BA-level collision check is resolved — there is no ambiguity risk in the *candidate sketch itself* that would block proceeding.
- **What remains carved out, consistent with §9.1/§9.2's own treatment**: as with the prompt-source and assertion-vocabulary candidates, the *exact final wording* (including the repeatable-step form, the exact provider:model argument format, and how it composes with FR-18b's flag at the documentation level) is not locked by this resolution — it is ratified, alongside §9.1 and §9.2's final wording, in the same BA+QA Gate-1 step-phrase pass. QA is asked to confirm, as part of that same pass, that the final wording for all three areas (prompt-source, assertion vocabulary, and provider/model targeting) composes cleanly under whatever Gherkin/Cucumber-compatible parsing approach the architect selects, and to write step-definition tests that would catch a future accidental collision if any of the three areas' wording changes after Gate 1.
