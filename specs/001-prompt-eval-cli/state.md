# Feature State: Prompt Evaluation CLI (qai-evaluator)

**Feature ID**: `001-prompt-eval-cli`
**Branch**: `001-prompt-eval-cli`
**Created**: 2026-06-28
**Coordinator**: team-coordinator
**Current gate**: none
**Current status**: discovery

## Deliverables index

| Document | Owner | Path | Version | Status |
|---|---|---|---|---|
| Functional spec | business-analyst | `specs/001-prompt-eval-cli/spec.md` | – | in progress |
| UX spec | ux-engineer | `specs/001-prompt-eval-cli/ux-spec.md` | – | not started |
| Technical plan | architect | `specs/001-prompt-eval-cli/plan.md` | – | not started |
| DB design | dba | `specs/001-prompt-eval-cli/db-design.md` | – | n/a |
| Security review | security-engineer | `specs/001-prompt-eval-cli/security-review.md` | – | not started |
| Test plan | qa-engineer | `specs/001-prompt-eval-cli/test-plan.md` | – | not started |
| Test cases | qa-engineer | `specs/001-prompt-eval-cli/test-cases.md` | – | not started |
| CI strategy | devops | `specs/001-prompt-eval-cli/ci-strategy.md` | – | not started |

## Classification

- **ux-engineer required: yes** — This is a user-facing CLI per CONVENTIONS §11. It exposes multiple user-facing commands (run all tests, run a single named test case, view/produce a report) and is an interactive multi-step workflow a human walks through (author `.feature` files → run → inspect report). The CLI clause and multi-step-workflow clause both apply. ux-engineer will pair with the BA before Gate 1 and re-engage before Gate 4.

## Tooling notes

- **Secret scanning (pre-commit gate) — undecided, flagged for security-engineer.**
  Per CONVENTIONS §7/§10, betterleaks is preferred, gitleaks is fallback.
  Current machine state (2026-06-28): `/Users/karinapedroza/betterleaks` is a Go *source* repo (Makefile, cmd/, go.mod) with **no prebuilt binary**, no `betterleaks` on PATH, and **no Go toolchain on PATH** (`go` not found). `gitleaks` is also not installed. So neither tool is currently runnable out-of-the-box. security-engineer to decide: build betterleaks (needs Go) vs. install gitleaks fallback, and wire the chosen tool as a pre-commit gate. Decision to be logged here when made.

## Reference material (read-only, do NOT copy code / add as deps without human approval)

- `/Users/karinapedroza/promptfoo` — prior art for CLI UX, eval/report data model, report output format.
- `/Users/karinapedroza/betterleaks` — team-preferred secret scanner (see Tooling notes).

## Raw human intent (input to business-analyst)

qai-evaluator: a CLI to test/evaluate prompts against multiple LLM providers. Modeled on promptfoo (not a fork). Four explicit improvements:

1. **Safer**: API keys/secrets in `.env` (already gitignored), never committed, never hardcoded in code/fixtures/specs. HARD requirement — flag to security-engineer.
2. **Easier to use**: test cases authored as Cucumber/Gherkin `.feature` files. User can run a single named test case OR all test cases in one invocation (cucumber-js tag / scenario-name filtering semantics).
3. **Reporting**: human-readable summary of prompt-vs-model results, similar in spirit to promptfoo's report, PLUS one addition promptfoo lacks — for every model call the report must show which tools were invoked during that call (surface MCP tool-call traces), so the human can validate their own MCP server behavior.
4. **Models**: "test prompts against all available models" = whichever providers/models the user has credentials for in `.env`, NOT literally every model that exists. Legitimate NEEDS-CLARIFICATION for the BA if unclear, but do not block bootstrap.

## Open feedback (cross-agent)

- _none_

## Activity log

<!-- Append-only. Most recent at the bottom. UTC ISO-8601 timestamps. -->

## 2026-06-28T00:00:00Z — team-coordinator — bootstrapped feature

- summary: Verified no collision (only `main`, no `specs/`); created branch `001-prompt-eval-cli` and feature dir from `main` root commit.
- input: human request to build qai-evaluator CLI (4 numbered improvement points above).
- output: this state.md (v1).
- next: classify user-facing (done: yes), then invoke business-analyst for spec discovery.
- artifacts: specs/001-prompt-eval-cli/state.md

## 2026-06-28T00:00:01Z — team-coordinator — classification + tooling recon

- summary: Classified feature as user-facing (CLI, multi-command, multi-step workflow) → ux-engineer required. Recon'd secret-scanning tooling: neither betterleaks (no binary, no Go) nor gitleaks currently runnable; flagged for security-engineer to resolve.
- input: CONVENTIONS §7, §10, §11; machine state of /Users/karinapedroza/betterleaks.
- output: classification + tooling notes recorded above.
- next: invoke business-analyst to draft spec.md from raw human intent.
- artifacts: specs/001-prompt-eval-cli/state.md
