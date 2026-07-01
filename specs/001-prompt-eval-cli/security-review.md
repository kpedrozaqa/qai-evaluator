# Security Review: Prompt Evaluation CLI (qai-evaluator)

**Feature ID**: `001-prompt-eval-cli`
**Owner**: security-engineer
**Version**: 0.3 (code-level review of `src/qai/` @ sha `53fef63` — see §6; supersedes the plan-level v0.2 posture in §0/§5 for merge purposes)
**Reviewed artifacts**: **v0.3 pass**: production code `src/qai/` at commit sha `53fef63`. **v0.2 pass**: plan.md v1.0, spec.md v0.5, ux-spec.md v0.2, repo working tree at base sha `cdb48f9`.
**Status**: **code-level APPROVE-WITH-CHANGES for Gate 4**, conditional on (a) developer committing the CSP one-liner and (b) a clean human `betterleaks` run (F-01). See §6. No merge-blocking finding remains; the two code findings are 1 low resolved-pending-commit + 1 low deferred.

---

## 0. v0.2 re-review summary (plan.md v1.0)

This version re-evaluates every v0.1 finding against the concrete architecture in plan.md v1.0. v0.1 was a spec/constraint-level review written before plan.md existed; its findings were tagged `[PLAN-DEPENDENT]` as design requirements the plan MUST satisfy. The plan now exists. Disposition of each:

| Finding | Sev | v0.2 disposition vs. plan.md v1.0 | Plan anchor |
|---|---|---|---|
| **F-01** scanner not yet wired | high | **ACTION ITEM** — scanner is betterleaks (chosen this session, §3; binary available, human runs it locally). Wiring it into pre-commit + CI is a devops/developer task, not done in this pass. Not a plan defect; plan §5 flags the gate must be live before the first code commit. Blocks Gate 4, not Gate 2. | §5, §6 risk row |
| **F-02** secret leak via error paths + 4 sinks | high | **CLOSED BY DESIGN** (modulo SDET negative test = action item). Plan mandates a single credential choke-point, adapter-only key visibility, reporters receive an already-redacted `ResultSet`, no key in `ResultCell`/`ErrorInfo`, error messages from provider type/status not raw upstream message. | §3.1, §3.2 (Credential access row), §3.4, §5 |
| **F-03** stored XSS in HTML report | high | **CLOSED BY DESIGN on the dominant vector** (autoescape + no-JS-required + self-contained), with **one residual hardening ASK** (explicit CSP `<meta>` tag not stated) — non-blocking developer ask, not a Gate-2 blocker. | §3.8, §5, §6 risk row, §7 task 14 |
| **F-04** output-path traversal | high→**residual-gap (now elevated to a tracked ASK)** | **PARTIAL.** Plan §3.8 echoes the resolved path and makes write-failure a named error, but does NOT state filename sanitization for a scenario-derived default path, nor symlink/traversal handling. Tracked developer ASK; low residual risk (local single-user). Not a Gate-2 blocker. | §3.8 |
| **F-05** TLS-only transport | medium | **ACTION ITEM** — plan does not explicitly state "HTTPS-only, no TLS-skip option." Default SDK behavior is HTTPS, so low residual; flag as a developer/SDET assertion. | (not addressed explicitly) |
| **F-06** report file perms/location | low | **PARTIAL / ACTION ITEM** — plan §3.8 sets a default output location (CWD, documented) ✅ but does not state file-permission mode. Developer ASK. | §3.8 |
| **F-07** deps pinned + scanned | medium | **ACTION ITEM, mostly closed-by-design** — plan §2 pins floors and lists a permissive-licensed dep set; CI dep-vuln scan is a devops/ci-strategy obligation. | §2, §5 |
| **F-08** HTML self-containment integrity | medium | **CLOSED BY DESIGN** — plan §3.8 mandates one file, all CSS inlined, no external `<link>`/`<script src>`/font/CDN/network reference; testable via Story 4 AC8. | §3.8, §6 |
| **F-09** redacted logging (4th sink) | medium | **CLOSED BY DESIGN** — plan §3.1 routes all output through the redacted-`ResultSet` boundary; credentials never enter a `ResultCell`/`ErrorInfo` and are never logged. Progress goes to stderr from the same engine that holds no key in cells. SDET negative test should treat logs/stderr as a sink. | §3.1, §3.7, §4 (Secret leakage row) |
| **F-10** SSRF (provider base-URL / MCP endpoint) | medium | **ACTION ITEM / residual** — plan §5 names the MCP-server trust boundary as the user's own and notes template/schema path handling, but does NOT discuss a provider base-URL override or MCP-URL scheme validation. Plan offers no base-URL override flag in §3.4, which lowers the provider-SSRF surface to near-zero; MCP-endpoint validation remains a developer ASK. | §3.4 (no base-URL flag), §5 |
| **ReDoS** (author regex, FR-04c) | low | **RESIDUAL GAP** — plan §2/§3.2/§7 task 6 use stdlib `re` for regex assertions but do **not** address catastrophic backtracking / a timeout on author-supplied patterns. Low severity (author attacks own local run). Tracked developer/SDET ASK; not a Gate-2 blocker. | §2, §3.2, §7 task 6 |

**Gate-2 posture (full statement in §5):** the PLAN is **security-acceptable to proceed to test-design**. Every high finding is either closed-by-design in plan.md (F-02, F-03's dominant vector) or a legitimate downstream implementation/CI obligation (F-01), not a plan defect. The medium/low residuals (F-04 path sanitization, F-05 TLS assertion, F-06 perms, F-10 MCP-URL validation, ReDoS timeout, CSP `<meta>`) are tracked action items for the developer/SDET/devops, none rising to a plan-revision blocker. This is **not** a merge sign-off (that is Gate 4, after code review + a clean scanner run); it is a plan-approval posture.

---

## 0a. Scanner-decision note (reconciliation flagged to coordinator)

The scanner is **`betterleaks`**, reconciled this session (see §3). state.md "Tooling notes" still records an earlier interim `gitleaks` recommendation, and plan.md §5 references the gate as unresolved. I did not edit state.md Tooling notes this pass. **Coordinator: reconcile the state.md Tooling-notes line to betterleaks.** No pre-existing logged human decision is being asserted here — this is a fresh reconciliation; the authoritative resolution should be logged by the coordinator. The team does not build or provision betterleaks (the human runs the binary locally); only wiring it into pre-commit + CI remains (F-01).

---

## 1. Scope

### What was reviewed
- **spec.md v0.5** security-bearing requirements: FR-01, FR-02, FR-03, FR-15, FR-16, FR-17, FR-19, and NFR-Security-01 (the hard secrets requirement). Also FR-10/FR-11/FR-12 (MCP tool-call trace capture) and FR-14a/FR-14b (JSON + static-HTML report sinks) as data-handling / output-surface concerns.
- **ux-spec.md v0.2** report sinks: C5 (terminal report), C6 (`--json` file), C7 (`--html` file), plus error-message wording requirements in §4 and the FR-14b static-HTML accessibility/no-JS baseline in §5.
- **Working tree** at `cdb48f9` — 5 tracked files (`.gitignore`, `README.md`, three `state.md`). `.gitignore` confirmed to ignore `.env` and `.env.*` (with `!.env.example` exception).
- **Binding constraints** C1 (platform-agnostic / cross-OS) and C2 (non-Node runtime) from state.md "Technical constraints" — these shape A06 (dependency surface differs by chosen language) and the scanner-integration recommendation.

### v0.2 — what plan.md v1.0 now lets me assess
plan.md v1.0 exists (Python 3.11+ / behave / Typer / Jinja2 / stdlib `json` / `mcp` SDK). This pass assessed the items v0.1 could not: TLS posture (A02/A10 — SDK-default HTTPS, no base-URL override flag in §3.4), the HTML templating engine (A03 — **Jinja2 with autoescape mandated ON, no `| safe`**, §3.8/§5), the dependency set (A06 — §2, permissive licenses, floors pinned), the file-write path (A01 — §3.8 default path + named write-failure error), and logging (A09 — §3.1 redacted-`ResultSet` boundary, progress to stderr only). The `[PLAN-DEPENDENT]` tags in §2/§4 are now resolved per-finding in §0 and in each finding's **v0.2 disposition** line below.

### What was NOT reviewed, and why
- **Production code** — none exists. A code-level re-review (per CONVENTIONS §7) happens after the architect peer-review of developer code, before Gate 4. The finding recommendations below become the code-review checklist.
- **A runnable secret scan** — not performed by this review pass. Scanner is betterleaks (chosen this session, §3; binary available to the human, not yet wired into this repo's pre-commit/CI gate — F-01). Only specs + README + `.gitignore` are tracked; no code/fixtures yet, so no new content to scan. F-01 stands as the wiring action item.

---

## 2. OWASP Top 10 checklist (2021) — v0.2 status against plan.md v1.0

| # | Category | Applicable? | Finding | Severity | v0.2 status |
|---|---|---|---|---|---|
| A01 | Broken Access Control | Partial | No multi-user authz (local single-user CLI). Real surface = report **output file path handling** (path traversal / writing outside intended dir via attacker-influenced `--json`/`--html` path or scenario-derived filename). F-04. | medium | partial — path echoed + named write-failure (§3.8); filename sanitization/symlink not stated → tracked ASK |
| A02 | Cryptographic Failures | Yes | Secrets at rest in `.env` (gitignored) — sound by design and enforced by the §3.1 credential choke-point. No home-grown crypto. Provider/MCP transport TLS posture: SDK-default HTTPS, plan exposes no TLS-skip option, no base-URL override flag (§3.4) — but not stated explicitly (F-05). Secrets-in-output (F-02) closed by design. | high (F-02) closed-by-design; medium (F-05) action-item | F-02 closed-by-design; F-05 action-item |
| A03 | Injection | Yes | **Dominant risk: HTML/script injection into the static HTML report (FR-14b).** Plan §3.8/§5 mandates Jinja2 **autoescape ON, no `\| safe`**, no-JS-required, self-contained → dominant vector closed by design (F-03). Residual: explicit CSP `<meta>` not stated (hardening ASK); ReDoS on author regex not addressed (§7 task 6 uses stdlib `re`); JSON via real serializer ✅ (§3.8 stdlib `json`). | **high** (F-03) closed-by-design (dominant) | F-03 closed-by-design + CSP ASK; ReDoS residual |
| A04 | Insecure Design | Yes | Threat model §4a. The §3.1 one-directional layering (only adapters see a key; reporters get a redacted `ResultSet`) makes the dominant abuse cases (secret leak, XSS) structurally hard. Residual abuse cases = path/SSRF/ReDoS action items. | medium | improved-by-design; residuals tracked |
| A05 | Security Misconfiguration | Yes | Error verbosity: §3.1/§5 build error messages from provider type/status, never the raw upstream message or auth header → F-02 path closed by design. File permissions/location: default location set (§3.8) but file-mode not stated (F-06). | high (F-02) closed-by-design | F-02 closed-by-design; F-06 partial action-item |
| A06 | Vulnerable & Outdated Components | Yes | Concrete dep set now known (§2): behave, Typer, rich, Jinja2, jsonschema, openai/anthropic SDKs, `mcp` SDK — all permissive-licensed, floors pinned. Lockfile + CI dep-vuln scan = devops/ci-strategy obligation (F-07). | medium | action-item (mostly closed-by-design) |
| A07 | Identification & Authn Failures | Partial | No user identity / session / password concept (local CLI). "Auth" = provider API credential only. Covered by A02/A05. | n/a (info) | closed |
| A08 | Software & Data Integrity Failures | Yes | §3.8 mandates one self-contained HTML file, all CSS inlined, no external `<link>`/`<script src>`/font/CDN/network reference — testable via Story 4 AC8 (F-08 closed by design). Dep integrity (lockfile/hashes) folds into F-07. | medium | F-08 closed-by-design |
| A09 | Logging & Monitoring Failures | Yes | "Logging too much" risk. §3.1 routes all human-visible output through a redacted `ResultSet`; no key enters a `ResultCell`/`ErrorInfo`; progress to stderr from the same key-free engine (F-09 closed by design). Logs are the 4th sink for the SDET negative test. | medium (F-09) closed-by-design | F-09 closed-by-design |
| A10 | Server-Side Request Forgery | Yes | No provider base-URL override flag in §3.4 → provider-SSRF + key-exfil-to-rogue-host surface near zero. MCP server endpoint is the user's own (§5) but scheme/redirect validation not stated (F-10). | medium | partial — provider surface near-zero; MCP-URL validation action-item |

---

## 3. Secret scan

- **Tool**: **betterleaks** (chosen — see below). Not yet wired into this repo's pre-commit/CI gate (F-01); not run by this review pass.
- **Run at**: `cdb48f9` — no scanner run performed by this review. Only specs + README + `.gitignore` are tracked (no code/fixtures yet to scan).
- **Interim manual check**: `git grep -nE` over the tracked files for common secret-shaped patterns — **0 matches** (stopgap only, not a substitute for betterleaks).
- **Result**: a clean betterleaks run with 0 findings is mandatory before merge (CONVENTIONS §7). The gate is not yet wired (F-01) — required for Gate 4, not a Gate-2 plan-approval blocker.

### Scanner tooling: betterleaks (chosen this session)

**Scanner choice: `betterleaks`** — the team-preferred tool per CONVENTIONS §7/§10, reconciled this session (relayed via coordinator). This supersedes the earlier interim `gitleaks` recommendation recorded in state.md "Tooling notes" (which should be reconciled to betterleaks — see §0a). The human has a working `betterleaks` binary locally and will install/run it themselves; there is **no team task to provision a Go toolchain or build/distribute the binary** — that is out of this team's scope.

What remains for the team:
- **Wiring** betterleaks as a pre-commit hook AND a blocking CI job is a devops/developer **action item** (not performed in this review pass — F-01).
- **Coverage requirement:** the wired scanner MUST scan, at minimum: source code, `.feature` files, prompt template files, JSON-schema fixture files, AND any report-output fixtures (committed sample JSON/HTML reports). It MUST NOT be configured to scan only a `src/` directory. `.env.example` (allowed by `!.env.example`) MUST contain only placeholder values (e.g. `OPENAI_API_KEY=`) and MUST itself be scanned. No allowlist entry may silence a real-looking secret without the human's explicit written consent logged in state.md (CONVENTIONS §7).

---

## 4. Findings detail

### F-01 — Secret scanner not yet wired into the pre-commit/CI gate
- **Severity**: high
- **Where**: environment / tooling (state.md "Tooling notes"); CONVENTIONS §7 gate.
- **Description**: The scanner is **betterleaks** (chosen this session, §3); the human has a working binary locally and runs it themselves. It is **not yet wired** into a pre-commit hook or a blocking CI job in this repo, so the CONVENTIONS §7 gate ("scanner runs before every commit; a non-empty finding blocks the commit") is not yet mechanically enforced on this branch. No team-side build/Go-toolchain task is involved.
- **Impact**: Until wired, Story 1 / NFR-Security-01 is not mechanically enforced in CI/pre-commit. This is the central control for the "Safer" pillar.
- **Recommendation**: Wire betterleaks as a pre-commit hook AND a blocking CI job before the first code commit, with coverage spanning `.feature`/template/schema/report-fixture files (not just source); `.env.example` placeholders-only and scanned (see §3).
- **v0.2 disposition**: **ACTION ITEM — not a plan defect.** plan §5 and the §6 risk row flag the gate must be live before any code commit and assign it to devops/security to resolve. Blocks Gate 4 (no clean scanner run = no merge), not Gate-2 plan approval. This review pass did not perform the wiring; no tracked code/fixtures exist yet to scan.
- **Status**: open (devops/developer action item).

### F-02 — Credential / secret leakage through error paths and the three report sinks
- **Severity**: high
- **Where**: [PLAN-DEPENDENT] — provider-call error handling, logging, and report rendering (terminal C5 / JSON C6 / HTML C7); no code yet. Spec anchors: FR-01, FR-02, NFR-Security-01, Story 1 AC1/AC4.
- **Description**: An authentication failure from a provider (FR-01/Story 1 AC4) is the highest-risk leak path. Provider SDKs and HTTP clients frequently include the `Authorization` header, the API key, or the full request in their exception messages / debug logs / stringified error objects. If any of those error objects are (a) printed to the terminal, (b) serialized into the JSON report, (c) rendered into the HTML report, or (d) written to a log file, the key leaks — violating FR-02 and NFR-Security-01 "under any run condition, including error paths." The key fragment must never appear in ANY of the four sinks (terminal, JSON file, HTML file, logs).
- **Impact**: Direct violation of the human's #1 hard requirement; a leaked key in a committed/shared JSON or HTML report (FR-14a/b artifacts are explicitly meant to be shared with a teammate per Story 4) would exfiltrate a live credential to wherever the report travels.
- **Recommendation**: The plan MUST mandate: (1) a single choke-point that sanitizes/redacts all provider-error objects before they reach ANY sink — never pass a raw SDK/HTTP exception to output; (2) explicit redaction of `Authorization` headers and any field whose name matches a key/secret/token pattern; (3) error messages constructed from a fixed allowlist of safe fields (provider name, model id, HTTP status class, a generic "authentication failed" cause) — NOT from the raw upstream message; (4) a test that triggers a deliberate auth failure and asserts no key fragment appears in terminal, JSON, HTML, or any log (this is exactly NFR-Security-01's testability clause (b) and Story 1 AC4 — hand to QA/SDET as a required negative test); (5) never log full request headers at any log level.
- **v0.2 disposition**: **CLOSED BY DESIGN** (modulo the SDET negative test = action item). Plan §3.1 confines credentials to the adapter layer (injected `Credentials`, never `os.environ` directly); the engine and three reporters never receive a key; reporters get an already-redacted `ResultSet`; `ResultCell.error`/`ErrorInfo` carry a redacted message (§3.1/§3.3); §5 builds auth-failure messages from provider type/status, never the key or auth header (the safe-field allowlist). Structural closure across all four sinks. Remaining action item: SDET negative test (auth failure → 0 key bytes in terminal/JSON/HTML/logs), plan §7 tasks 2 & 12.
- **Status**: closed-by-design (SDET negative test = open action item).

### F-03 — HTML/script injection into the static HTML report (FR-14b) from untrusted model + MCP tool-call output
- **Severity**: high
- **Where**: [PLAN-DEPENDENT] — HTML report generation for FR-14b; ux-spec C7 / §5. Spec anchors: FR-09–FR-14, FR-10/FR-11/FR-12 (MCP trace), Story 4 AC3 (args + output shown).
- **Description**: The HTML report renders, in a browser, content this CLI does NOT control: (a) raw model response text, (b) MCP tool-call **input arguments**, and (c) MCP tool-call **output/result** (FR-12, Story 4 AC3). A model can be prompted (or an MCP server/tool can be made) to emit `<script>…</script>`, `<img src=x onerror=…>`, event-handler attributes, `<iframe>`, `javascript:` URIs, or markup that breaks out of the surrounding element. If the report generator interpolates these strings into HTML without contextual output-encoding, the resulting file executes attacker-influenced script when the human (or a teammate, on a different machine — FR-14b's whole point) opens it. This is stored XSS in a local file. The fact that the human is told the report is "safe to share" makes the blast radius worse.
- **Impact**: Arbitrary script execution in the context of a `file://` page when a report is opened; can read other local files the browser permits, exfiltrate to the network (defeating the "no network" intent of the artifact), or phish the reviewer. Untrusted-output-rendered-as-markup is the canonical A03 stored-XSS pattern.
- **Recommendation**: The plan MUST require: (1) **contextual output-encoding / auto-escaping by default** for ALL dynamic values (model text, tool name, tool args, tool output, scenario names, file paths) — use a templating engine with auto-escaping ON, or an HTML builder that escapes by construction; never string-concatenate untrusted data into HTML; (2) treat model/tool output as text, never as HTML/markdown-rendered-to-HTML, unless a sanitizer (allowlist-based, e.g. DOMPurify-equivalent for the chosen runtime) is applied — and prefer plain-text-escaped display; (3) a restrictive inline **Content-Security-Policy** `<meta>` tag (e.g. `default-src 'none'; style-src 'self' 'unsafe-inline'`) consistent with ux-spec §5's no-JS-required baseline — if the report needs no JavaScript to render (ux-spec §5 explicitly wants a no-JS content baseline), CSP can forbid script entirely, which neutralizes injected `<script>`; (4) the HTML must be fully self-contained with NO remote asset/script/stylesheet references (also required by FR-14b "no network request" and reinforced by F-08); (5) the JSON report (C6/FR-14a) must be valid, properly-escaped JSON (use a real serializer, never hand-built JSON) so the same untrusted strings can't break JSON structure or inject when later parsed/rendered by another tool. Hand QA/SDET a malicious-output test: a scenario whose model/tool output contains `<script>` / `onerror=` payloads, asserting the generated HTML renders them inert (escaped text), not executed.
- **v0.2 disposition**: **CLOSED BY DESIGN on the dominant vector + one residual hardening ASK.** Plan §5 mandates Jinja2 **autoescape ON, no `| safe`** on any model/tool/user-derived value (the single most important control) and names MCP tool results as untrusted text under the same rule; §3.8 mandates one self-contained file (CSS inlined, no external `<link>`/`<script src>`/CDN/network ref, no JS required); §3.8 uses stdlib `json.dump` (a real serializer); §6/§7 task 14 carry an "autoescape blocks injected script; no external refs" test. **Residual ASK (non-blocking, developer-level):** the plan does NOT include the restrictive inline **CSP `<meta>` tag** (e.g. `default-src 'none'`). Since the report is no-JS-by-design, a `script-src 'none'` CSP is cheap defense-in-depth that neutralizes injected `<script>` even if an autoescape gap ever slipped through. Recommended the developer add it during task 14; not a Gate-2 blocker — autoescape + no-`|safe` already closes the dominant vector.
- **Status**: closed-by-design (dominant vector); CSP `<meta>` = open hardening ASK (developer, non-blocking).

### F-04 — Report-output file path traversal / write-outside-intended-location
- **Severity**: medium
- **Where**: [PLAN-DEPENDENT] — `--json <path>` / `--html <path>` handling (ux-spec C6/C7) and any default/derived output filename. Spec anchors: FR-14a, FR-14b.
- **Description**: The CLI writes files to a human-supplied path. If a default filename is derived from a scenario name (untrusted author input) or if the supplied path is not constrained, a path containing `../`, an absolute path, a symlink, or shell-significant characters could cause a write outside the intended output directory or overwrite an unintended file. ux-spec §4 already notes write-failure must be a distinct, named error (good) but does not address path safety.
- **Impact**: Overwrite of unrelated files; writing a report (potentially containing F-02 leakage) to an unexpected location. Lower severity because it requires the operator's own path input on a local single-user tool, but scenario-name-derived default filenames make it author-influenced.
- **Recommendation**: Plan MUST: (1) resolve and validate output paths; if deriving a filename from a scenario name, sanitize it to a safe basename (strip path separators, `..`, control chars); (2) refuse to follow symlinks for the output target or document the resolved absolute path it will write to (ux-spec §4 already wants the path echoed — reuse that); (3) create files with least-permissive mode (F-06).
- **v0.2 disposition**: **PARTIAL — default-filename risk closed by design; operator-path handling = tracked developer ASK.** §3.8 sets a fixed safe default filename `./qai-report-<UTC-timestamp>.{json,html}` (NOT derived from any untrusted scenario name → eliminates the author-influenced-default sub-risk), makes an unwritable path a named stderr error + non-zero exit, and ux §4 echoes the resolved path. Not stated: handling of an operator-supplied path containing `..`/absolute/symlink. Low residual (local single-user). Developer: `pathlib.Path.resolve()`, echo absolute target, don't follow a symlink for the output target. Not a Gate-2 blocker.
- **Status**: partial — default-filename closed by design; operator-supplied-path traversal/symlink = open developer ASK (low residual).

### F-05 — Provider / MCP transport must be TLS-only
- **Severity**: medium
- **Where**: [PLAN-DEPENDENT] — provider HTTP client + MCP transport.
- **Description**: Provider API calls and any networked MCP transport carry the API key (provider) and potentially sensitive prompt/tool data. Plaintext HTTP, or a client configured to skip TLS certificate verification, would expose credentials and data in transit.
- **Impact**: Credential/data interception (A02).
- **Recommendation**: Plan MUST mandate HTTPS for all provider endpoints, no `insecure`/`verify=false` TLS-skip option exposed by default, and standard cert validation. If a provider base-URL override is offered, constrain it (see F-10).
- **v0.2 disposition**: **ACTION ITEM (low residual).** Plan doesn't state TLS-only explicitly, but the chosen SDKs default to HTTPS and §3.4 exposes no `--insecure` flag and no base-URL override → default posture is TLS-validated HTTPS. Developer/SDET: keep cert verification on; don't add a TLS-skip option. No plan revision needed.
- **Status**: open (developer/SDET action item, low residual).

### F-06 — Report file permissions and default output location
- **Severity**: low
- **Where**: [PLAN-DEPENDENT] — file write for JSON/HTML reports.
- **Description**: Report files may contain prompt content, model output, and tool-call data (sensitive-ish), and — if F-02 is ever violated — secrets. World-readable files in a shared/temp dir broaden exposure.
- **Impact**: Information exposure on multi-user hosts.
- **Recommendation**: Write report files with owner-only-ish permissions (e.g. 0600/0644 per platform norms — note C1 cross-OS); default output to the project/working dir, not a world-readable temp dir; document the default path.
- **v0.2 disposition**: **PARTIAL / ACTION ITEM.** §3.8 defaults output to CWD (documented) ✅; file-permission mode not stated. Developer: set a least-permissive mode on the written report. Low severity.
- **Status**: open (developer action item, low).

### F-07 — New dependencies must be pinned and scanned (composition differs by C2 runtime)
- **Severity**: medium
- **Where**: [PLAN-DEPENDENT] — dependency manifest (does not exist yet; depends on C2 runtime choice).
- **Description**: This feature needs several third-party libraries (HTTP client, Gherkin/Cucumber-compatible parser, HTML templater, JSON-schema validator, MCP client/SDK). Each is new attack surface (A06). The set and ecosystem depend on the non-Node runtime the architect selects.
- **Impact**: Vulnerable transitive deps; supply-chain risk.
- **Recommendation**: Plan + CI MUST: pin exact versions with a lockfile; run a dependency vulnerability scanner in CI (devops/ci-strategy); minimize the count of deps that touch untrusted input (parser, templater) and prefer well-maintained ones. Re-review the actual manifest at plan-review v0.2.
- **v0.2 disposition**: **ACTION ITEM (mostly closed by design).** Concrete dep set now known (§2: behave, Typer, rich, Jinja2, jsonschema, openai/anthropic SDKs, `mcp` SDK — all permissive, floors pinned). Lockfile + CI dep-vuln scan = devops/ci-strategy obligation.
- **Status**: open (devops/CI action item).

### F-08 — HTML report supply-chain / self-containment integrity
- **Severity**: medium
- **Where**: [PLAN-DEPENDENT] — HTML report template/assets.
- **Description**: If the HTML report references any remote CSS/JS/font/CDN asset, it (a) breaks FR-14b's "no network request / opens with no server" guarantee and Story 4 AC8, and (b) creates an integrity surface (remote asset could change / be MITM'd) and a privacy leak (opening the report phones home). A bundled template asset is also a supply-chain artifact that must be integrity-controlled.
- **Impact**: Violated functional guarantee; A08 integrity + privacy leak.
- **Recommendation**: HTML report MUST be fully self-contained — all CSS inline, no remote `<script>`/`<link>`/`<img src=http…>`/font URLs. This dovetails with F-03's CSP `default-src 'none'`. QA should assert the generated HTML contains no `http://`/`https://` asset references and renders fully offline.
- **v0.2 disposition**: **CLOSED BY DESIGN.** §3.8 mandates one self-contained file, CSS inlined, no external `<link>`/`<script src>`/font/CDN/network reference; testable via Story 4 AC8 (renders fully offline). §7 task 14 asserts no external refs.
- **Status**: closed-by-design.

### F-09 — Verbose/debug logging must not capture secrets, full prompts, or full tool args
- **Severity**: medium
- **Where**: [PLAN-DEPENDENT] — logging framework / verbose mode.
- **Description**: A `--verbose`/`--debug` mode that dumps full requests/responses, headers, or MCP tool arguments could write secrets (Authorization header) and sensitive prompt/tool data to stdout or a log file. This is the A09 "logging too much" failure mode and overlaps F-02.
- **Impact**: Secret/sensitive-data leak via logs (compounds F-02).
- **Recommendation**: Plan MUST: route all logging through the same redaction choke-point as F-02; never log Authorization headers or raw credential env values even at max verbosity; treat log files as a fourth sink for the NFR-Security-01 no-secret guarantee (terminal, JSON, HTML, AND logs).
- **v0.2 disposition**: **CLOSED BY DESIGN.** §3.1 keeps credentials out of `ResultCell`/`ErrorInfo` and out of all human-visible output; progress goes to stderr from the same key-free engine (§3.7). Logs/stderr are the 4th sink for the F-02 SDET negative test.
- **Status**: closed-by-design (covered by the F-02 negative test).

### F-10 — SSRF via provider base-URL override and MCP server endpoint
- **Severity**: medium
- **Where**: [PLAN-DEPENDENT] — outbound call configuration (provider base URL if overridable; MCP server URL).
- **Description**: If the plan exposes a configurable provider base URL or accepts an MCP server endpoint from `.feature`/config input, an attacker-influenced URL (e.g. `http://169.254.169.254/…` cloud metadata, `http://localhost:…` internal services, `file://`) could turn the CLI into an SSRF agent — and the provider path would also receive the real API key, leaking it to the attacker-chosen host. MCP server endpoints are an inherent outbound surface (the tool consumes/observes MCP calls).
- **Impact**: SSRF to internal/metadata endpoints; credential exfiltration if a key is sent to an attacker-controlled "provider" URL.
- **Recommendation**: Plan should: treat any provider base-URL override as security-sensitive — if offered, restrict to https, validate host, and NEVER send a provider's credential to a non-default host without explicit operator opt-in; for MCP endpoints, document that the operator is responsible for the trust of MCP servers they configure, validate the scheme, and avoid auto-following redirects to unexpected hosts. Re-assess concretely at plan-review v0.2.
- **v0.2 disposition**: **PARTIAL / ACTION ITEM.** §3.4 offers no provider base-URL override → provider-SSRF + key-exfil-to-rogue-host surface near zero. MCP server endpoint is the user's own (§5) but scheme/redirect validation not stated. Developer: validate the MCP endpoint scheme, don't auto-follow redirects to unexpected hosts. Not a Gate-2 blocker.
- **Status**: partial — provider surface near-zero by design; MCP-URL validation = open developer action item.

### 4a. Threat model / abuse cases (A04 Insecure Design)

| Abuse case | Vector | Mitigated by |
|---|---|---|
| Committed API key | author pastes key into `.feature`/code/fixture | `.env`-only (FR-01) + gitignore + scanner gate (F-01) + scanner coverage of `.feature`/fixtures |
| Key leaked in error output | provider auth error echoes key/header | F-02 redaction choke-point + negative test |
| Key leaked in shared report | JSON/HTML artifact carries key fragment | F-02 (same choke-point applied to all sinks) |
| Stored XSS in HTML report | malicious model/tool output rendered as markup | F-03 output-encoding + CSP + self-containment (F-08) |
| Malicious `.feature`/template/schema file | path traversal / ReDoS via author-supplied regex / huge file | F-04 path sanitize; bound regex/parse (ReDoS) — see note below |
| Write report outside intended dir | crafted `--json`/`--html` path or scenario-derived name | F-04 path validation |
| SSRF / key exfiltration via URL | provider base-URL / MCP endpoint override | F-10 |

**ReDoS note (sub-finding of A03):** FR-04c lets authors supply regex assertions ("response should match the pattern `<regex>`"). A catastrophic-backtracking regex against a large model response could hang the run (local DoS). Low severity (author attacks their own run), but the plan should prefer a non-backtracking/bounded regex engine or apply a timeout.
**v0.2 disposition:** **RESIDUAL GAP (low).** Plan §2/§3.2/§7 task 6 use stdlib `re` (a backtracking engine) for regex assertions and do not mention a timeout/bound. Developer/SDET: apply a timeout or length bound on author-supplied regex evaluation. Low severity (author attacks own local run); not a Gate-2 blocker.

---

## 5. Sign-off

**This is a GATE-2 (plan-approval) posture, NOT a merge sign-off.** Merge sign-off is Gate 4, after code review + a clean scanner run.

**Gate-2 verdict: the PLAN is SECURITY-ACCEPTABLE to proceed to test-design.** No high finding is a plan defect:
- **F-02** (secret leak across error paths + 4 sinks) — **closed by design** (§3.1 credential confinement, redacted `ResultSet`, safe-field error allowlist).
- **F-03** (HTML XSS) — **closed by design** on the dominant vector (§5 Jinja2 autoescape ON, no `| safe`; §3.8 self-contained, no-JS); CSP `<meta>` is a non-blocking hardening ASK.
- **F-01** (scanner not yet wired) — **action item**, not a plan defect; blocks Gate 4, not Gate 2.

The medium/low residuals (F-04 operator-path handling, F-05 TLS assertion, F-06 file mode, F-10 MCP-URL validation, ReDoS timeout, CSP `<meta>`) are tracked developer/SDET/devops action items; none requires a plan revision.

### Gate-2 checklist
- [x] **Plan-level re-review complete** — plan.md v1.0 reviewed against OWASP Top 10; per-finding disposition in §0.
- [x] **All high findings closed-by-design-in-plan or tracked as downstream action items** — yes (F-02/F-03 closed by design; F-01 action item). No high finding is an unaddressed plan gap.
- [ ] **Secret scan clean** — NOT MET (no scanner wired yet, F-01). Required for Gate 4, not Gate 2.
- [ ] **Code-level re-review complete** — N/A yet (no code). Happens after architect peer-review, before Gate 4.
- [ ] **Security-engineer approves MERGE** — **NOT YET** (Gate 4 only; pending code review + clean scanner run + the action items below).

### Action items (owners)
1. **[devops/developer]** Wire `betterleaks` (the chosen scanner — see §3) as a pre-commit hook AND a blocking CI job, covering `.feature`/template/schema/report-fixture files (not just source); `.env.example` placeholders-only and scanned. The binary is available (the human runs it locally); this review did not perform the wiring. Closes F-01 once live. Required before Gate 4.
2. **[developer]** Implementation obligations from the closed-by-design findings + residuals: F-02 redaction choke-point (build to the §3.1 contract); F-03 add CSP `<meta>` (hardening); F-04 resolve/echo operator-supplied output path + no symlink-follow; F-05 no TLS-skip option; F-06 least-permissive file mode; F-10 validate MCP endpoint scheme; ReDoS timeout/bound on author regex.
3. **[QA/SDET]** Required negative tests: (a) deliberate auth failure → assert no key fragment in terminal/JSON/HTML/logs (NFR-Security-01 clause b, Story 1 AC4); (b) malicious model/tool output with `<script>`/`onerror=` → assert HTML renders inert; (c) `.env.example` and all fixtures pass the secret scan.
4. **[devops/CI]** F-07: lockfile + pinned versions + dependency-vulnerability scan in CI.

---

## 6. Code-level review — `src/qai/` @ sha `53fef63` (v0.3, pre-Gate-4)

**Reviewed at**: commit `53fef63` (`feat(001-prompt-eval-cli): implement qai evaluation CLI`). Full suite green (62 passed / 3 skipped / 1 xfailed). This pass walks OWASP against the *actual code* in `src/qai/`, focused on the plan-review risk areas (F-01/F-02/F-03/F-08 + ReDoS). It follows the architect peer review, per CONVENTIONS §7.

**Code-level verdict: APPROVE-WITH-CHANGES.** No merge-blocking finding. Two low findings (§6.2). The dominant-risk controls from the plan review are **verified implemented in-code** (§6.1). Gate-4 sign-off is **conditional** on §6.3.

### 6.1 Controls verified IMPLEMENTED in-code

- **F-02 redaction choke-point — VERIFIED.** `src/qai/models.py:168 build_error_cell()` constructs the error message from the exception **type name only** (`type(error).__name__`) and *deliberately does not interpolate `str(error)`* (models.py:183 comment marks it as the leak vector). A second-layer `redact()` (models.py:159) is applied to both `kind` and `message` (models.py:190). `ErrorInfo` (models.py:78) is documented as never carrying raw SDK text; credentials never enter a `ResultCell`. `src/qai/engine.py:109-112` routes **every** provider exception (`except BaseException`) through `build_error_cell` — the single choke-point — so no SDK exception string reaches any sink. Error messages are built from safe fields, not raw SDK exceptions. Matches the §3.1 plan contract. **Confirmed across all four sinks: terminal, JSON, HTML, logs (stderr).**
- **F-03 / F-08 HTML safety — VERIFIED.** `src/qai/reporters.py:235` builds the Jinja2 `Environment(autoescape=select_autoescape(default=True, default_for_string=True))` → **autoescape ON**. Grep confirms **no `| safe` filter anywhere** in reporters.py; all dynamic values (`{{ cell.response_text }}`, `{{ cell.model_ref }}`, tool names, scenario) are autoescaped by construction. The template is **fully self-contained**: all CSS inlined in a `<style>` block, **no `http://`/`https://` asset references**, no external `<link>`/`<script src>`/font/CDN, no JS required for content. An inline restrictive **CSP `<meta>`** is present (reporters.py:149): `default-src 'none'; style-src 'unsafe-inline'; img-src data:`. Untrusted model/tool output renders inert. Matches §3.8/§5.
- **ReDoS input-cap — PRESENT (partial).** `src/qai/evaluator.py:28 _MAX_REGEX_INPUT = 100_000` caps the response length fed to an author-supplied `re.search` (evaluator.py:62-65). This blunts input-scaled backtracking but is **not** a wall-clock bound on the pattern itself (see §6.2 finding 2).
- **F-06 file perms — PRESENT.** Report writers set least-permissive mode and raise a named error on write failure (reporters.py §"File writers"). Not a finding this pass.

### 6.2 Code-level findings

#### CR-01 — [Low] HTML CSP `<meta>` missing `base-uri 'none'; form-action 'none'`
- **Severity**: low
- **Where**: `src/qai/reporters.py:149` (the `Content-Security-Policy` `<meta>`).
- **Current value**: `default-src 'none'; style-src 'unsafe-inline'; img-src data:`.
- **Description**: `base-uri` and `form-action` do **not** fall back to `default-src` in CSP. Without them, injected `<base href>` or `<form action>` markup is not covered by the existing `default-src 'none'`. Residual risk is very low (the report is no-JS, self-contained, opened over `file://`, and autoescape already renders injected markup inert as the primary control) — this is defense-in-depth hardening, not a live exploit given autoescape holds.
- **Recommendation**: append `base-uri 'none'; form-action 'none'` to the CSP `<meta>` content (one-line change).
- **Disposition**: **RESOLVED-PENDING-COMMIT.** The developer is applying this one-line CSP addition now; I will re-verify at the developer's fix commit. Not a merge blocker on its own, but part of condition (a) for Gate-4 sign-off (§6.3).

#### CR-02 — [Low, DEFERRED] No wall-clock timeout on author-supplied regex assertions (ReDoS)
- **Severity**: low
- **Where**: `src/qai/evaluator.py:62-65` (`re.search(pattern, text)` on author-supplied `pattern`).
- **Description**: Author-supplied regex assertions (FR-04c) run on stdlib `re`, a backtracking engine. The `_MAX_REGEX_INPUT` = 100k input cap (evaluator.py:28) bounds *input-length*-driven blowup, but a pathological pattern can still exhibit catastrophic backtracking within the capped input. A true bound would need a wall-clock timeout (e.g. a subprocess/signal-based limit or a non-backtracking engine such as `re2`). Low severity: the author attacks their own local single-user run (self-DoS), no cross-user or credential impact.
- **Recommendation**: add a wall-clock timeout (or `re2`) around author-regex evaluation as a hardening item.
- **Disposition**: **DEFERRED — NOT a merge blocker.** Carried as a tracked post-v1 / hardening item. Accepted for v1 given the input-cap partial mitigation and self-DoS-only threat model.

### 6.3 In-flight JSON-parity fix — control the fix MUST NOT regress

The developer is adding `error.kind` + `response_text` to the JSON sink (`_result_set_to_dict`, reporters.py:105) so the terminal/JSON dict reaches parity with the HTML dict (reporters.py:220). **Security constraint (already relayed to the developer; recorded here as a control the fix must preserve):** the new JSON fields MUST be the **already-redacted** values sourced from the `ResultCell`/`ErrorInfo` (i.e. `cell.error.kind`, `cell.error.message`, `cell.response_text`) — **never** a raw SDK exception, `str(exc)`, or any un-redacted value. Because those cell fields are produced solely by the `build_error_cell` choke-point (§6.1), sourcing from them preserves F-02 by construction. **I will re-verify the redaction choke-point is intact at the fix commit.** This is a no-regression condition on the fix, not a new finding.

### 6.4 The hard gate — betterleaks (F-01) is a mandatory human pre-merge action

`betterleaks` is **not on PATH** on this machine and the §7 secret gate is **not yet auto-wired** (F-01 remains open). Running the scanner is **not** a developer/agent task and was **not** performed by this review pass (CONVENTIONS §12 — no build/install of a scanner mid-review). **A clean `betterleaks` run by the human — 0 findings — over at minimum `src/qai/`, `tests/fixtures/`, and `.env.example` is a MANDATORY pre-merge action.** Interim manual secret-shape inspection of `src/qai/` returned 0 findings (only `.env` variable *names* appear, in `credentials.py`, never values) — a stopgap, not a substitute for betterleaks. **My Gate-4 security sign-off is explicitly conditional on that clean betterleaks run.**

### 6.5 Gate-4 security posture (explicit)

**I am a security APPROVE for merge — APPROVE-WITH-CHANGES — conditional on all of:**
1. **(a) CSP one-liner committed** — developer adds `base-uri 'none'; form-action 'none'` to reporters.py:149 (CR-01); re-verify at the fix commit.
2. **(b) Clean human `betterleaks` run** — 0 findings over `src/qai/`, `tests/fixtures/`, `.env.example` (F-01). This is the one required human pre-merge action; coordinator to surface it at Gate 4.
3. **(no-regression rider)** the in-flight JSON-parity fix keeps the F-02 redaction choke-point intact — new JSON fields carry already-redacted cell values only (§6.3); re-verify at the fix commit.

**Deferred (tracked, NOT blocking merge):** CR-02 ReDoS wall-clock bound → post-v1 hardening.

With (a) and (b) satisfied and the no-regression rider held, this is a clean security approve. Absent a clean betterleaks run, the sign-off does not hold — that gate is non-negotiable (CONVENTIONS §7).
