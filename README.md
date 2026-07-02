# qai-evaluator

Test prompts against LLM providers using Gherkin feature files. Inspired by [promptfoo](https://github.com/promptfoo/promptfoo) with three key differences: API keys live in `.env` (never in test files), test cases are authored as plain Gherkin, and every run shows which MCP tools were called — so you can validate your MCP server behavior alongside your prompts.

Providers: **OpenAI**, **Anthropic**, **Google Gemini**. Whichever keys you have in `.env`, those providers run. No key = provider skipped silently.

---

## Requirements

- Python 3.11 or newer
- pip

---

## Installation

```bash
# 1. Clone
git clone https://github.com/your-org/qai-evaluator.git
cd qai-evaluator

# 2. Create a virtual environment
python3 -m venv .venv

# 3. Activate it
#    macOS / Linux:
source .venv/bin/activate
#    Windows (PowerShell):
.venv\Scripts\Activate.ps1

# 4. Install
pip install -e .
```

### Verify the tool is installed

```
qai --help
```

Expected output:

```
Usage: qai [OPTIONS] COMMAND [ARGS]...

 qai-evaluator — test prompts against LLM providers using Gherkin feature files.

Commands:
  list  Discover and validate scenarios; print one row per scenario + file path.
  run   Run scenarios against the resolved provider set and render the report.
```

If you see `command not found`, your virtual environment is not active. Run the activate line above and try again.

---

## API key setup

Copy the template and fill in your real keys:

```bash
cp .env.example .env
```

Open `.env` and add the keys for the providers you want to use:

```dotenv
OPENAI_API_KEY=sk-...
ANTHROPIC_API_KEY=sk-ant-...
GOOGLE_API_KEY=AIza...
```

You only need the keys for the providers you intend to test. Any provider whose key is absent is skipped — no error.

`.env` is gitignored. Never commit it. Never put a key anywhere else.

> **VS Code users**: if VS Code shows "terminal environment injection is disabled", you can safely ignore it — `qai` reads `.env` directly from the project directory and does not rely on VS Code's terminal injection.

---

## Writing test scenarios

Create a `.feature` file anywhere in your project (or a dedicated `features/` folder). Each `Scenario` is one evaluation cell — one prompt sent to one or more providers.

### Minimal example

```gherkin
# features/my_first_eval.feature

Feature: Tone check

  Scenario: Friendly greeting
    Given the prompt is:
      """
      You are a helpful assistant. Say hello to the user.
      """
    When I run the evaluation
    Then the response should contain "hello"
```

### Targeting a specific provider and model

```gherkin
Scenario: Anthropic only
  Given the model under test is "anthropic:claude-opus-4-8"
  And the prompt is:
    """
    Summarize the concept of recursion in one sentence.
    """
  When I run the evaluation
  Then the response should contain "function"
```

If you omit `Given the model under test is`, pass `--provider provider:model` on the command line (e.g. `--provider anthropic:claude-haiku-4-5-20251001`). qai always requires a full `provider:model` reference — a bare provider name is not enough to call the API.

### Multi-model comparison

```gherkin
Scenario: Compare providers
  Given the model under test is "anthropic:claude-opus-4-8"
  And the model under test is "openai:gpt-4o"
  And the prompt is:
    """
    Explain recursion in one sentence.
    """
  When I run the evaluation
  Then the response should contain "function"
```

Use multiple `And the model under test is` steps in one scenario to run the same prompt across several models in a single pass. The report shows one row per model.

### Checking MCP tool calls

```gherkin
Scenario: Weather tool invoked
  Given the model under test is "openai:gpt-4o"
  And the prompt is:
    """
    Use the weather tool to get today's forecast for London.
    """
  When I run the evaluation
  Then the tool "get_weather" should have been called
```

```gherkin
Scenario: No tool called
  Given the prompt is:
    """
    Just say hello, do not call any tools.
    """
  When I run the evaluation
  Then no tool should have been called
```

### Assertion reference

| Step | What it checks |
|---|---|
| `Then the response should contain "text"` | Response includes the literal string |
| `Then the response should match the pattern "regex"` | Response matches the regular expression |
| `Then the response should match the JSON schema "path/to/schema.json"` | Response parses as JSON and validates against the schema |
| `Then the tool "name" should have been called` | Named MCP tool was invoked during the run |
| `Then no tool should have been called` | No MCP tool was invoked |

---

## Running evaluations

### Check what scenarios are found

Before running, confirm `qai` can see your feature files:

```bash
qai list
# or point at a specific directory:
qai list --path features/
```

Output — one row per scenario:

```
Friendly greeting    features/my_first_eval.feature
Anthropic only       features/my_first_eval.feature
```

If a file has a syntax error, `list` reports it and exits non-zero — nothing runs.

### Run all scenarios

```bash
qai run
```

`qai` looks for `.feature` files starting from the current directory. It looks for `.env` starting from `--path` and walks up to the project root, so placing `.env` at the root and pointing `--path` at a subdirectory (e.g. `features/`) works as expected.

```bash
# Point at a different directory that has both features/ and .env:
qai run --path path/to/project
```

### Run a single scenario by name

```bash
qai run --scenario "Friendly greeting"
```

The name must match exactly (case-sensitive, no wildcards).

### Narrow to one provider

```bash
qai run --provider openai
```

Only scenarios that either target `openai` explicitly or target no specific provider will run. Scenarios that target a different provider are skipped.

### Save reports

```bash
# JSON report:
qai run --json results.json

# HTML report (opens in any browser, no server needed):
qai run --html results.html

# Both at once:
qai run --json results.json --html results.html
```

The HTML report is fully self-contained — one file, no network required, works offline.

---

## Reading the terminal report

```
qai evaluation report

 Results
┌────────────────────┬──────────────────────────┬─────────┬────────────────────────┐
│ Scenario           │ Model                    │ Outcome │ Tools                  │
├────────────────────┼──────────────────────────┼─────────┼────────────────────────┤
│ Friendly greeting  │ openai:gpt-4o            │ PASS    │ no tools invoked       │
│ Friendly greeting  │ anthropic:claude-opus-4  │ PASS    │ no tools invoked       │
│ Weather tool       │ openai:gpt-4o            │ PASS    │ get_weather            │
└────────────────────┴──────────────────────────┴─────────┴────────────────────────┘

Summary
PASS 3  FAIL 0  ERROR 1  SKIPPED 0
```

| Outcome | Meaning |
|---|---|
| `PASS` | All assertions passed |
| `FAIL` | One or more assertions failed |
| `ERROR` | The provider returned an error (network, quota, etc.) |
| `SKIPPED` | Scenario requires a provider whose key is absent from `.env` |

---

## Exit codes

| Code | Meaning |
|---|---|
| `0` | All scenarios ran (FAIL/ERROR in results do not change the exit code) |
| `1` | Configuration or authoring error — no run started (bad path, malformed feature file, no credentials, unknown scenario name) |

---

## Credential safety

- Keys are read from `.env` only — never from test files, CLI arguments, config, or environment variables set manually.
- No key value ever appears in terminal output, JSON reports, HTML reports, or error messages.
- An authentication failure shows only the provider name and error type — never a key fragment.

---

## CI integration

The repo ships a GitHub Actions workflow (`.github/workflows/ci.yml`) that tests across macOS, Linux, and Windows on Python 3.11 / 3.12 / 3.13. It runs `betterleaks` secret scanning, `ruff` lint, `pip-audit` dependency scanning, and the full test suite.

For your own CI, set provider API keys as repository secrets and reference them in the workflow. Do not hard-code them.
