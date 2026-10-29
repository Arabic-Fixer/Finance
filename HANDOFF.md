# Agent Handoff

## Read first

Read [`AGENTS.md`](AGENTS.md), [`SPEC.md`](SPEC.md), [`BUILD_PLAN.md`](BUILD_PLAN.md), [`ACCEPTANCE.md`](ACCEPTANCE.md), and [`CLAUDE_HANDOFF.md`](CLAUDE_HANDOFF.md) before repository work. This file records the current status and next step.

## Roles

Claude is the orchestrator: it writes prompts, reviews Codex reports, and cannot see the repository. Codex executes repository work. Reports should include commit hashes, exact commands, clean-worktree results, and `git diff --stat`. Never ask the product owner to paste real statement content.

## Rules pointer

[`AGENTS.md`](AGENTS.md) is the source of truth for scope, privacy, financial integrity, testing, licensing, and session close. Do not touch `tests/samples/`; do not print sample content; use `Decimal`; do not start Milestone 2 task 2.

## Last verified

- Date: 2026-10-29.
- Verified code `HEAD`: `249e56953e9bb7ee81da37d66671c2bd15b38cd2`.
- Clean-worktree command from `/private/tmp/aipre-verify-249e569`: `PYTHONPATH=/private/tmp/aipre-verify-249e569 /Users/amr/Documents/ChatGPT/Ai-Pre/.venv/bin/python -m pytest -q` — **158 passed, 0 failed**.
- The sample-path guard was run against an empty temporary directory; it resolved `core/extraction.py` under the verification worktree. The checker and row-hash script were not run on real statements. Real sample counts and row hashes remain **UNVERIFIED**.

## Current state

Milestone 1 extraction now stores description-only lines below the last transaction on each page in `Transaction.trailing_text`, flags those rows, and applies balance-line and repeated-footer exclusions first. The sample checker requires a directory argument or `SAMPLES_DIR` and emits sanitized counts only. Milestone 2 task 1 exists; task 2 is not started.

## In flight

- The pre-trailing-text WIP remains at `stash@{0}` (`pre-trailing-text-design`); do not drop or pop it.
- Backups remain at `/Users/amr/Documents/ChatGPT/Ai-Pre-wip-2026-10-29.patch` (19,383 bytes) and `/Users/amr/Documents/ChatGPT/Ai-Pre-wip-untracked-2026-10-29.tgz` (5,340 bytes).
- Product-owner decision dated 2026-10-29: capture applies to the final transaction on every page after structural footer exclusions. The Layout A locale-test fixture's final row was made non-wrapped because that row is not needed to prove the locale amount; its zero-flag assertion remains unchanged.
- Approved assertion edits are limited to the two trailing-text tests in `tests/test_generality_hardening.py`; see `ACCEPTANCE.md` and `CLAUDE_HANDOFF.md` for dates and details.
- No real-sample command or row-hash comparison was run. Expected counts and row-index history are recorded as unverified in `ACCEPTANCE.md`.

## Decisions pending

- None for the completed code change. Real sample counts and description hashes need local verification by the product owner.

## Next step

Run the documented count and row-hash commands from `ACCEPTANCE.md` using a private sample directory outside the repository. Do not send document contents to the agent.

## Do not do

- Never print, copy, log, or describe sample content; do not touch `tests/samples/`.
- Do not add dependencies, external AI calls, OCR, UI, API, database, queue, authentication, or payments without explicit approval.
- Do not use floats for money, silently alter uncertain values, weaken assertions, or start Milestone 2 task 2.
- State what was not verified or run in every handoff update.
