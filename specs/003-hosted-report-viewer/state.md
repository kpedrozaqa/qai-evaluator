# Feature State: Hosted / Web Report Viewer (Server Component)

**Feature ID**: `003-hosted-report-viewer`
**Branch**: _(none yet — deliberately deferred; see Bootstrap note below)_
**Created**: 2026-06-29
**Coordinator**: team-coordinator
**Current gate**: none
**Current status**: backlog (not started)

## Bootstrap note (deviation from Convention §1, logged intentionally)

Per Convention §1, a feature is normally `specs/NNN-kebab-name/` + a dedicated branch off trunk + `state.md` created day one. This feature is a **backlog item**, not a feature entering discovery — it was carved out of `001-prompt-eval-cli`'s §6 "Out of scope" and the human asked only to **preserve it as a future-feature draft**, not to start work.

Decision (team-coordinator, 2026-06-29): create the `specs/` directory and this minimal backlog `state.md` now, but **defer git-branch creation until someone actually starts discovery on this feature**. Rationale: (1) "day one" = the day discovery starts, which has not happened; (2) an empty long-lived branch off `main` adds branch-namespace clutter and stale-branch risk for work nobody is doing; (3) the active branch `001-prompt-eval-cli` is mid-flow with uncommitted context and must not be disturbed. When this feature is picked up, the coordinator must: pick/confirm the branch name `003-hosted-report-viewer`, create it off the current trunk, check it out, invoke the business-analyst, and update this header (`Branch`, `Current status: discovery`).

## Origin

Carved out of `specs/001-prompt-eval-cli/spec.md` §6 "Out of scope" (line 151), verbatim:

> A hosted/web report viewer or any server component — scope is a local CLI and the report it produces; whether the report has a non-terminal (e.g., file-based) form at all is in §7, but a hosted viewing service is explicitly out of scope regardless.

Relationship to 001: 001 (qai-evaluator) is scoped to a **local CLI and the report it produces** (terminal-readable per NFR-Reporting-01; an optional non-terminal/file-based report form is 001's own open question Q-secondary in §7, and is NOT this feature). This feature is the distinct **hosted/web viewing service / server component** that 001 explicitly excludes regardless of 001's report format. Likely depends on 001's report data model as an input; this feature would consume/serve that, not redefine it.

## Deliverables index

| Document | Owner | Path | Version | Status |
|---|---|---|---|---|
| Functional spec | business-analyst | `specs/003-hosted-report-viewer/spec.md` | – | not started |
| UX spec | ux-engineer | `specs/003-hosted-report-viewer/ux-spec.md` | – | not started |
| Technical plan | architect | `specs/003-hosted-report-viewer/plan.md` | – | not started |
| DB design | dba | `specs/003-hosted-report-viewer/db-design.md` | – | not started |
| Security review | security-engineer | `specs/003-hosted-report-viewer/security-review.md` | – | not started |
| Test plan | qa-engineer | `specs/003-hosted-report-viewer/test-plan.md` | – | not started |
| Test cases | qa-engineer | `specs/003-hosted-report-viewer/test-cases.md` | – | not started |
| CI strategy | devops | `specs/003-hosted-report-viewer/ci-strategy.md` | – | not started |

## Classification

- **ux-engineer required: undecided** — to be classified by the coordinator when this feature is picked up for discovery. A hosted/web report viewer is very likely user-facing (web UI), but that is not pre-judged here before discovery. Recorded as undecided rather than guessed.

## Raw intent (seed for the business-analyst when this feature starts)

A future, separate feature for a **hosted / web report viewer** (and/or any associated server component) that lets users view qai-evaluator (001) reports outside the terminal — analogous to promptfoo's separate `view` web UI. This is explicitly a **hosted viewing service / server component**, distinct from 001's local-CLI-plus-terminal-report scope, and distinct from 001's own open question about whether the report has a non-terminal *file-based* form (that file-format question belongs to 001 §7, not here). No requirements have been gathered yet; this is a backlog placeholder only.

## Activity log

<!-- Append-only. Most recent at the bottom. UTC ISO-8601 timestamps. -->

## 2026-06-29T14:00:00Z — team-coordinator — created backlog feature (no branch)

- summary: Created this feature as a **backlog draft** at the human's request to preserve a `001` out-of-scope item as its own future feature. Picked next ordinal `003` (after `001` and the just-created `002`). Created `specs/003-hosted-report-viewer/` and this minimal `state.md` with `status: backlog`. **Deliberately did NOT create a git branch** and did NOT check out anything — see "Bootstrap note" above for the §1 deviation rationale. Stayed on `001-prompt-eval-cli`; did not touch `001`'s files. No spec/plan/test/code authored (coordinator does not author deliverables).
- input: human request (relayed) — "Document these as future features... add them to the current structure as drafts (each is a different feature)"; source bullet `specs/001-prompt-eval-cli/spec.md` §6 line 151.
- output: this state.md (backlog placeholder).
- next: when someone decides to start this feature, coordinator creates branch `003-hosted-report-viewer` off trunk, checks it out, classifies user-facing, and invokes business-analyst for spec discovery. Until then: no action.
- artifacts: specs/003-hosted-report-viewer/state.md
