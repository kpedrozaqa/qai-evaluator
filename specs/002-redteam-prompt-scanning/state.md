# Feature State: Red-teaming / Adversarial Prompt Security Scanning

**Feature ID**: `002-redteam-prompt-scanning`
**Branch**: _(none yet — deliberately deferred; see Bootstrap note below)_
**Created**: 2026-06-29
**Coordinator**: team-coordinator
**Current gate**: none
**Current status**: backlog (not started)

## Bootstrap note (deviation from Convention §1, logged intentionally)

Per Convention §1, a feature is normally `specs/NNN-kebab-name/` + a dedicated branch off trunk + `state.md` created day one. This feature is a **backlog item**, not a feature entering discovery — it was carved out of `001-prompt-eval-cli`'s §6 "Out of scope" and the human asked only to **preserve it as a future-feature draft**, not to start work.

Decision (team-coordinator, 2026-06-29): create the `specs/` directory and this minimal backlog `state.md` now, but **defer git-branch creation until someone actually starts discovery on this feature**. Rationale: (1) "day one" = the day discovery starts, which has not happened; (2) an empty long-lived branch off `main` adds branch-namespace clutter and stale-branch risk for work nobody is doing; (3) the active branch `001-prompt-eval-cli` is mid-flow with uncommitted context and must not be disturbed. When this feature is picked up, the coordinator must: pick/confirm the branch name `002-redteam-prompt-scanning`, create it off the current trunk, check it out, invoke the business-analyst, and update this header (`Branch`, `Current status: discovery`).

## Origin

Carved out of `specs/001-prompt-eval-cli/spec.md` §6 "Out of scope" (line 150), verbatim:

> Red-teaming / adversarial prompt security scanning (promptfoo's red-team feature set) — this feature is about correctness/behavior evaluation, not vulnerability scanning.

Relationship to 001: 001 (qai-evaluator) is scoped to **correctness/behavior** evaluation of prompts against models. This feature is the distinct **security/vulnerability-scanning** concern (adversarial prompt red-teaming, à la promptfoo's red-team feature set) that 001 explicitly excludes. It is a sibling capability, not a sub-feature of 001.

## Deliverables index

| Document | Owner | Path | Version | Status |
|---|---|---|---|---|
| Functional spec | business-analyst | `specs/002-redteam-prompt-scanning/spec.md` | – | not started |
| UX spec | ux-engineer | `specs/002-redteam-prompt-scanning/ux-spec.md` | – | not started |
| Technical plan | architect | `specs/002-redteam-prompt-scanning/plan.md` | – | not started |
| DB design | dba | `specs/002-redteam-prompt-scanning/db-design.md` | – | not started |
| Security review | security-engineer | `specs/002-redteam-prompt-scanning/security-review.md` | – | not started |
| Test plan | qa-engineer | `specs/002-redteam-prompt-scanning/test-plan.md` | – | not started |
| Test cases | qa-engineer | `specs/002-redteam-prompt-scanning/test-cases.md` | – | not started |
| CI strategy | devops | `specs/002-redteam-prompt-scanning/ci-strategy.md` | – | not started |

## Classification

- **ux-engineer required: undecided** — to be classified by the coordinator when this feature is picked up for discovery (it likely shares 001's user-facing CLI character, but that is not assumed here and must not be pre-judged before discovery). Recorded as undecided rather than guessed.

## Raw intent (seed for the business-analyst when this feature starts)

A future, separate feature for **red-teaming / adversarial prompt security scanning** — i.e. probing prompts/models for vulnerabilities (injection, jailbreaks, unsafe outputs, etc.), in the spirit of promptfoo's red-team feature set. This is explicitly a **vulnerability-scanning** concern, distinct from 001's correctness/behavior evaluation. No requirements have been gathered yet; this is a backlog placeholder only.

## Activity log

<!-- Append-only. Most recent at the bottom. UTC ISO-8601 timestamps. -->

## 2026-06-29T14:00:00Z — team-coordinator — created backlog feature (no branch)

- summary: Created this feature as a **backlog draft** at the human's request to preserve a `001` out-of-scope item as its own future feature. Picked next ordinal `002` (highest existing was `001`). Created `specs/002-redteam-prompt-scanning/` and this minimal `state.md` with `status: backlog`. **Deliberately did NOT create a git branch** and did NOT check out anything — see "Bootstrap note" above for the §1 deviation rationale. Stayed on `001-prompt-eval-cli`; did not touch `001`'s files. No spec/plan/test/code authored (coordinator does not author deliverables).
- input: human request (relayed) — "Document these as future features... add them to the current structure as drafts (each is a different feature)"; source bullet `specs/001-prompt-eval-cli/spec.md` §6 line 150.
- output: this state.md (backlog placeholder).
- next: when someone decides to start this feature, coordinator creates branch `002-redteam-prompt-scanning` off trunk, checks it out, classifies user-facing, and invokes business-analyst for spec discovery. Until then: no action.
- artifacts: specs/002-redteam-prompt-scanning/state.md
