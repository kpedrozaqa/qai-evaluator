# QAI Evaluator — OSS Launch Pitch Deck

Audience: Hacker News / Product Hunt / GitHub README visitors. Goal: star + try `qai init`, not a funding ask.

---

## Slide 1 — Hook

**Prompt eval config shouldn't require a YAML degree.**

(visual: screenshot of a gnarly promptfoo YAML matrix config, red circles on the confusing parts)

---

## Slide 2 — One-liner

**QAI Evaluator: red-team your prompts in plain English.**

Write eval scenarios as Given/When/Then. No YAML matrix to learn.

---

## Slide 3 — Before / After

Left: promptfoo YAML config snippet.
Right: equivalent `.feature` file using Gherkin (Given/When/Then).

Caption: "Same eval. Readable by your safety team, not just your engineers."

---

## Slide 4 — How it works

1. Write a scenario in a `.feature` file
2. `qai run` executes it against your configured providers
3. Get a report — pass/fail, redteam flags, diffs

(3-box diagram)

---

## Slide 5 — Redteam is first-class

Safety/redteam scanning isn't a plugin you bolt on later — it's a first-class scenario type from day one.

---

## Slide 6 — Who it's for

- Safety/compliance reviewers who need to read (and write) eval cases without learning a YAML schema
- QA engineers who already think in BDD
- Devs who want eval specs that double as living documentation

---

## Slide 7 — Roadmap

- `pip install qai` — packaging in progress
- Hosted report viewer
- Provider coverage growing (OpenAI, Anthropic, Gemini, MCP tools today)

Honest note: promptfoo has more providers and a bigger community today. We're not chasing parity — we're solving a different problem (readability, redteam-first) for a different buyer.

---

## Slide 8 — Status

Early, OSS, building in public. Spec-driven development — every feature has a public spec/plan/test trail in the repo.

---

## Slide 9 — CTA

⭐ Star the repo · Try `qai init` · Contribute

GitHub: https://github.com/kpedrozaqa/qai-evaluator

---

## Open items before launch

- [x] LICENSE file (MIT)
- [x] pyproject.toml: version 0.1.0, authors/urls/classifiers added
- [x] Confirmed `qai` taken on PyPI (unrelated package) — staying with `qai-evaluator`
- [ ] Demo GIF/screenshot for slide 1 and 3
- [ ] Push repo to GitHub (kpedrozaqa/qai-evaluator)
