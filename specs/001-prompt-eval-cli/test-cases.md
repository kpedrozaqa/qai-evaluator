# Test Cases: Prompt Evaluation CLI (qai-evaluator)

**Feature ID**: `001-prompt-eval-cli`
**Owner**: qa-engineer
**Version**: 0.1
**Based on**: test-plan.md v0.1, spec.md v0.5, plan.md v1.1

> Tables only — one row per TC. Each TC maps to a FR and a Story. SDET fills the "Automated by" column.

---

## Unit layer

| TC-ID | Story/FR | Description | Precondition | Steps summary | Expected result | Priority |
|---|---|---|---|---|---|---|
| TC-001 | S1 / FR-01, FR-02 | `.env` loader — key present → `Credentials` populated, key value never logged | Temp `.env` with one fake key `sk-test-fake-not-a-real-key-0000` | Invoke `Credentials` loader; capture all stdout/stderr | Provider appears in credentialed set; key string absent from all output | P1 |
| TC-002 | S1 / FR-01 | `.env` loader — missing key → provider absent, no crash | Temp `.env` with no key for Provider Y | Invoke loader | Provider Y absent from eligible set; no exception raised | P1 |
| TC-003 | S1 / FR-02 | Redaction choke-point — `ResultCell` never contains a credential-shaped string | Mock adapter raises auth error carrying fake key fragment | Build `ResultCell` from error; inspect all fields | No field in `ResultCell` contains the fake key fragment | P0 |
| TC-004 | S2 / FR-04b | Plan-builder invariant — both prompt-source steps present → authoring error | `EvaluationPlan` builder with inline + template steps both set | Call builder; assert raised error | Error names scenario, file, and both conflicting steps | P2 |
| TC-005 | S2 / FR-04b | Plan-builder invariant — neither prompt-source step present → authoring error | `EvaluationPlan` builder with no prompt-source step set | Call builder | Error names scenario and file; says no prompt source found | P2 |
| TC-006 | S2 / FR-04a | Plan-builder — inline prompt mode accepted | Builder with only inline step | Call builder | `prompt_source` is `Inline`; no error | P2 |
| TC-007 | S2 / FR-04a | Plan-builder — template-file prompt mode accepted | Builder with only template-file step + variable step | Call builder | `prompt_source` is `TemplateFile`; no error | P2 |
| TC-008 | S2 / FR-04b, FR-18a | Step-vocabulary registration — no AmbiguousStep collision across all three vocabularies [WORDING-PENDING] | All three step vocabularies registered under behave's `parse` matcher | Trigger behave's registration-time check | `AmbiguousStep` is NOT raised; all steps registered cleanly | P1 |
| TC-009 | S2 / FR-04b | Step-vocabulary collision guard — artificially overlapping wording raises AmbiguousStep [WORDING-PENDING] | Two step definitions with deliberately overlapping patterns injected | Attempt to register both | `AmbiguousStep` raised at registration time, not at run time | P1 |
| TC-010 | S5 / FR-18 | Provider/model precedence — FR-18a (per-scenario step) wins over FR-18b flag | Scenario carries `ModelRef` step; run also has `--provider` flag | Call precedence resolution function | Resolved set = scenario's `ModelRef`; flag ignored for this scenario | P3 |
| TC-011 | S5 / FR-18 | Provider/model precedence — FR-18b flag wins over FR-15 floor when no FR-18a step | Scenario has no targeting step; `--provider anthropic` flag set; all three firms credentialed | Call resolution function | Resolved set = `anthropic` only | P3 |
| TC-012 | S5 / FR-18, FR-15 | Provider/model precedence — FR-15 floor used when neither FR-18a nor FR-18b applies | Scenario has no targeting step; no `--provider` flag; two firms credentialed | Call resolution function | Resolved set = the two credentialed providers | P3 |
| TC-013 | S5 / FR-19 | Precedence resolution — credential value never accepted as targeting argument | Resolution function called with a key-shaped string as provider name | Call function | `ValueError` or named validation error raised; fake key not used as a provider name | P1 |
| TC-014 | S4 / FR-09, FR-13 | Outcome enum — all four values (`PASS`/`FAIL`/`ERROR`/`SKIPPED`) are distinct | Four `ResultCell` objects, one per outcome | Inspect enum values and labels | All four are structurally distinct; no two share the same value or label | P1 |
| TC-015 | S4 / FR-14 | Outcome distinction — FAIL vs ERROR are different enum members | `ResultCell` with `FAIL` and one with `ERROR` | Compare `outcome` fields | `FAIL != ERROR` (ran-but-unmet vs did-not-run) | P1 |
| TC-016 | S4 / FR-11 | `ToolCapture` enum — RECORDED / NONE_INVOKED / NOT_APPLICABLE are three distinct values | Three `ResultCell` objects with different `tool_capture` values | Inspect enum values | All three are structurally distinct | P1 |
| TC-017 | S4 / FR-04c | Assertion evaluator — text-contains: pass case | Mocked response containing expected substring | Run evaluator | `AssertionResult.outcome = PASS`; category = `text_contains` | P1 |
| TC-018 | S4 / FR-04c | Assertion evaluator — text-contains: fail case | Mocked response NOT containing expected substring | Run evaluator | `AssertionResult.outcome = FAIL`; category = `text_contains` | P1 |
| TC-019 | S4 / FR-04c | Assertion evaluator — regex: pass case | Mocked response matching pattern | Run evaluator | `AssertionResult.outcome = PASS`; category = `regex` | P1 |
| TC-020 | S4 / FR-04c | Assertion evaluator — JSON-schema: pass case | Mocked JSON response valid against fixture schema | Run evaluator | `AssertionResult.outcome = PASS`; category = `json_schema` | P1 |
| TC-021 | S4 / FR-04c | Assertion evaluator — JSON-schema: fail case | Mocked response NOT valid against fixture schema | Run evaluator | `AssertionResult.outcome = FAIL`; category = `json_schema` | P1 |
| TC-022 | S4 / FR-04c | Assertion evaluator — tool-call assertion: pass ("tool X was called") | `ResultCell.tool_calls` contains tool named X | Run evaluator | `AssertionResult.outcome = PASS`; category = `tool_call` | P1 |
| TC-023 | S4 / FR-04c | Assertion evaluator — tool-call assertion: fail (wrong tool called) | `ResultCell.tool_calls` contains tool named Y, not X | Run evaluator | `AssertionResult.outcome = FAIL`; category = `tool_call` | P1 |
| TC-024 | S4 / FR-04c | Assertion evaluator — negative tool-call ("no tool should be called"): pass | `ResultCell.tool_calls` empty; `tool_capture = NONE_INVOKED` | Run evaluator | `AssertionResult.outcome = PASS` | P1 |
| TC-025 | S4 / FR-11, FR-12 | `ToolCall` — args_available/result_available flags present and independently settable | Construct `ToolCall` with `args_available=True, result_available=False` | Inspect object | Both flags present; `arguments` accessible; `result` absent | P1 |
| TC-026 | S4 / FR-09, FR-14a | Terminal reporter pure function — renders outcome labels (PASS/FAIL/ERROR/SKIPPED) as text, not color-only | `ResultSet` with one cell per outcome | Call render function; strip ANSI from output | All four labels appear as literal strings in stripped output | P1 |
| TC-027 | S4 / FR-09, FR-14a | Terminal reporter — tool-call detail section present for RECORDED capture; absent (but section shown) for NONE_INVOKED | `ResultSet` with one RECORDED cell and one NONE_INVOKED cell | Call render function | RECORDED cell shows tool name; NONE_INVOKED cell shows "no tools invoked" explicitly | P1 |
| TC-028 | S4 / FR-13 | Terminal reporter — overall summary totals correct | `ResultSet` with 2 PASS + 1 FAIL + 1 ERROR + 1 SKIPPED | Call render function | Summary shows 2/1/1/1 breakdown | P1 |
| TC-029 | S4 / FR-14a | JSON reporter pure function — output is valid JSON with expected top-level keys | `ResultSet` fixture | Call JSON render function | `json.loads` succeeds; keys for cells and summary present | P1 |
| TC-030 | S4 / FR-14b | HTML reporter pure function — output is valid HTML with escaped model content | `ResultSet` with a cell whose response is `<b>hello</b>` | Call HTML render function | Output contains `&lt;b&gt;hello&lt;/b&gt;`; no unescaped `<b>` in source | P0 |
| TC-031 | S3 / FR-08 | Progress emitter mode selection — TTY vs non-TTY chosen at startup from `Console.is_terminal` | Mock `Console.is_terminal = False` | Instantiate emitter | Non-TTY implementation selected; no rich live region | P2 |

---

## Integration layer

| TC-ID | Story/FR | Description | Precondition | Steps summary | Expected result | Priority |
|---|---|---|---|---|---|---|
| TC-040 | S2 / FR-04, FR-05 | `qai list` — valid `.feature` file → one row per scenario with file path | Real temp dir with one `.feature` file containing two scenarios | Invoke `qai list --path <dir>` | Two rows output; each row shows scenario name + file path | P2 |
| TC-041 | S2 / FR-05 | `qai list` — malformed Gherkin → named parse error; does not silently skip | Temp dir with one malformed `.feature` file | Invoke `qai list` | Error message names file and problem; exit non-zero; no silent skip | P2 |
| TC-042 | S2 / FR-04b | `qai list` — scenario with both prompt-source modes → authoring error at list time | `.feature` fixture with both inline + template steps in same scenario | Invoke `qai list` | Error names scenario + file + conflicting steps; no model call attempted | P2 |
| TC-043 | S2 / FR-04b | `qai list` — scenario with neither prompt-source mode → authoring error at list time | `.feature` fixture with no prompt-source step | Invoke `qai list` | Error names scenario + file; no model call attempted | P2 |
| TC-044 | S2 / AC-S2-3 | `qai list` — two scenarios with same name across two files → collision flagged | Two `.feature` files each with a scenario named "Check tone" | Invoke `qai list` | Both scenarios shown OR collision error; neither silently dropped | P2 |
| TC-045 | S1 / FR-01, FR-02 | `.env` loader integration — real temp file with fake key → key present in `Credentials`, not in any log output | Real temp `.env` file in temp dir | Load `Credentials` from temp file; capture stdout/stderr | `Credentials` contains provider; fake key string absent from all captured output | P1 |
| TC-046 | S4 / FR-10, FR-11, FR-12 | MCP session wrapper — tool invoked: name, args, result captured with availability flags | In-process MCP server double; one `call_tool` invocation | Run evaluation cell with MCP session; inspect `ResultCell.tool_calls` | `tool_calls[0].name` set; `args_available=True`; `result_available=True`; `tool_capture=RECORDED` | P1 |
| TC-047 | S4 / FR-11 | MCP session wrapper — zero tools invoked: `NONE_INVOKED` captured | In-process MCP server double; model call with no tool invoked | Run cell | `tool_calls` empty; `tool_capture=NONE_INVOKED` | P1 |
| TC-048 | S4 / FR-11 | MCP session wrapper — call errors before tool phase: `NOT_APPLICABLE` | Mock adapter raises exception before MCP tool phase | Run cell | `tool_capture=NOT_APPLICABLE`; distinguished from `NONE_INVOKED` | P1 |
| TC-049 | S1/S5 / FR-03 | Mocked OpenAI adapter — missing credential → `SKIPPED(MISSING_CREDENTIALS)`, not crash | `Credentials` with no OpenAI key; mocked adapter | Run one scenario cell targeting OpenAI | `outcome=SKIPPED`; reason = `MISSING_CREDENTIALS`; no exception propagated | P1 |
| TC-050 | S5 / FR-17 | Zero providers configured → pre-flight FR-17 message, no model calls attempted | Empty `Credentials` | Invoke engine | Pre-flight error message emitted; no `ProviderClient.call()` invoked; non-zero exit | P1 |
| TC-051 | S4 / FR-14a | JSON reporter — write to `tmp_path`, re-read; content parity with terminal detail | `ResultSet` fixture | Call JSON reporter with temp path; `json.loads` the file | Parsed JSON matches `ResultSet` cell count, outcomes, summary totals | P1 |
| TC-051b | S4 / FR-14a | JSON reporter — unwritable path → named error on stderr, non-zero exit | Path in a non-existent + non-creatable directory | Call JSON reporter | Named error on stderr; no silent fallback to terminal-only; non-zero exit | P2 |
| TC-052 | S5 / FR-15 | [OLLAMA-PENDING] Ollama — reachability-gated eligibility (deferred; do not implement until BA resolves FR-15 non-credential availability nuance per plan.md §8 item 5) | n/a | n/a | n/a | DEFERRED |
| TC-053 | S4 / FR-14b | HTML reporter — write to `tmp_path`; all CSS inlined, zero external asset URLs | `ResultSet` fixture | Call HTML reporter; read file; parse HTML | No `http://`/`https://` in `<link>`, `<script src>`, or any URL attribute; `<style>` block present | P0 |
| TC-054 | S4 / FR-14b | HTML reporter — write-failure → named error, non-zero exit | Unwritable path | Call HTML reporter | Named error on stderr; non-zero exit; no silent terminal-only fallback | P2 |

---

## E2E layer

| TC-ID | Story/FR | Description | Precondition | Steps summary | Expected result | Priority |
|---|---|---|---|---|---|---|
| TC-060 | S1 / FR-01, FR-02 | `qai run` with `.env` present — terminal shows no key value; JSON + HTML reports contain no key | `.env` with fake key; adapter mock returns success; `--json` + `--html` flags | Invoke `qai run`; read stdout + JSON + HTML files | Fake key string absent from stdout, JSON file, HTML file | P1 |
| TC-061 | S3 / FR-06 | `qai run --scenario "B"` — exactly one scenario executed and reported | Three `.feature` scenarios A, B, C; adapter mocked | Invoke with `--scenario "B"` | Report contains exactly one result for scenario B | P2 |
| TC-062 | S3 / FR-07 | `qai run` (no filter) — all three scenarios executed and reported | Three `.feature` scenarios; adapter mocked | Invoke `qai run` | Report contains three results | P2 |
| TC-063 | S3 / FR-08 | `qai run --scenario "Z"` — no match → named error, nothing run | `.feature` files with A, B, C; adapter mocked | Invoke with `--scenario "Z"` | Error message "no matching scenario" emitted; report empty; non-zero exit | P2 |
| TC-064 | S4 / FR-09, FR-10, FR-11, FR-13 | Full pipeline — report shows per-cell detail incl. MCP tool-call section and overall summary | One scenario; mock adapter returns tool-call response (`RECORDED`) | Invoke `qai run` | Terminal output shows: scenario name, model id, outcome, tool name, summary totals | P1 |
| TC-065 | S4 / FR-14b, AC-S4-8 | File:// HTML no-server render (Story 4 AC8 mandatory boundary test) — HTML file opens and renders full report with no server, no network | `qai run --html <tmp_path/report.html>` | Invoke `qai run`; open HTML file at `file://<abs_path>` with network disabled; parse HTML structure | Full per-cell detail, three-way `ToolCapture` labels, and summary totals present in parsed HTML without any HTTP request | P1 |
| TC-066 | S5 / FR-15 | E2E — "run all" with two credentialed providers → results for those two only | `.env` with fake keys for OpenAI + Anthropic; no Gemini key; adapters mocked | Invoke `qai run` | Report shows results only for OpenAI and Anthropic; no Gemini result; no error demanding Gemini key | P3 |
| TC-067 | S5 / FR-18b | E2E — `--provider anthropic` narrows to one provider for provider-agnostic scenario | All three firms credentialed; scenario has no FR-18a step | Invoke `qai run --provider anthropic` | Report contains only Anthropic results for that scenario | P3 |
| TC-068 | S4 / FR-14 | E2E — FAIL vs ERROR distinction visible in terminal output | Scenario where assertion fails (FAIL) and a separate scenario where adapter raises error (ERROR); adapters mocked | Invoke `qai run`; inspect terminal output | "FAIL" and "ERROR" are visibly distinct labels in output; not the same string/symbol | P1 |

---

## Non-functional layer

| TC-ID | Story/FR | Description | Precondition | Steps summary | Expected result | Priority |
|---|---|---|---|---|---|---|
| TC-SEC-01 | S1 / FR-02, NFR-Security-01 | Auth-failure key-leak — fake key appears in ZERO sinks (stdout + JSON + HTML + stderr/log) | Mock adapter raises auth error carrying fake key fragment `sk-test-fake-not-a-real-key-0000`; run with `--json` + `--html` | Invoke `qai run`; capture stdout, stderr; read JSON file; read HTML file | Fake key string not found in ANY of the four sinks; all four asserted in same test | P0 |
| TC-SEC-02 | S4 / FR-14b | Malicious-payload HTML-inert — script/onerror payloads in model response and tool args render as escaped entities only | Mocked response = `<script>alert(1)</script>`; tool arg = `<img src=x onerror=alert(1)>`; run with `--html` | Invoke `qai run`; read HTML file | (a) payloads appear only as `&lt;script&gt;…` / escaped entities; (b) zero `http://`/`https://` external refs in file; (c) no `<script>` tag sourced from untrusted content | P0 |
| TC-SEC-03 | S1 / NFR-Security-01, F-01 | Secret-scan-clean fixtures — `.env.example` and all committed fixture files pass betterleaks scan | All committed `.feature`, prompt-template, schema, and sample report fixtures present; `.env.example` contains placeholder values only | Run betterleaks over all tracked paths | Zero findings; no real-looking key-shaped string in any tracked file | P0 |
| TC-NFR-01 | NFR-Reliability-01 | Failure isolation — one cell ERROR → siblings complete; run exits cleanly | Three scenarios; mock adapter raises timeout on cell 2 only | Invoke `qai run` | Cell 2 outcome = ERROR; cells 1 and 3 complete and are reported; exit code = 0 (operational completion) | P1 |
| TC-NFR-02 | Plan §3.7, §4 | Non-TTY progress — piped run emits ≥ 1 plain stderr line per cell state transition, no ANSI codes | Three scenario cells; stdout/stderr piped (non-TTY mode) | Invoke `qai run` with piped output; capture stderr | ≥ 3 status lines on stderr (one per cell); no ANSI escape sequences in any line | P1 |
| TC-NFR-03 | ux §5, plan §4 | Color-independence — terminal report legible with ANSI stripped and `NO_COLOR=1` | `ResultSet` with one each of PASS/FAIL/ERROR/SKIPPED | Render terminal report with `NO_COLOR=1`; strip ANSI from output | Literal strings "PASS", "FAIL", "ERROR", "SKIPPED" all present in stripped output | P1 |
| TC-NFR-04 | Plan §4 | `qai list` performance — discovery of ≤ 100 scenarios completes in < 1.5 s, no network | 100 `.feature` fixture files; no network access | Time `qai list --path <dir>` | Wall time < 1.5 s | P2 |
| TC-NFR-05 | Plan §4 | Memory ceiling — 50-scenario × 5-model run stays under 256 MB RSS | Mocked adapter; 50 `.feature` files × 5 fake models | Invoke `qai run`; measure peak RSS at completion | Peak RSS < 256 MB | P3 |
| TC-NFR-06 | ux §5, plan.md §3.8 | HTML a11y baseline — semantic structure and text labels present | HTML report from a completed run | Parse HTML | `<table>` with `<th scope>` present; outcome labels as text (not color-only); heading hierarchy valid | P2 |
