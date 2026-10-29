# Agent Handoff

## Read first

Read [`AGENTS.md`](AGENTS.md), [`SPEC.md`](SPEC.md), [`BUILD_PLAN.md`](BUILD_PLAN.md), [`ACCEPTANCE.md`](ACCEPTANCE.md), and [`CLAUDE_HANDOFF.md`](CLAUDE_HANDOFF.md) before repository work. This file is the current source of truth for status and next steps; `CLAUDE_HANDOFF.md` contains the task history and approved trailing-text design.

## Roles

Claude is the orchestrator: it writes prompts, reviews Codex reports, and cannot see the repository. Codex executes repository work. Claude requires evidence in reports: commit hashes, exact commands, clean-worktree results, and `git diff --stat`. Never ask the product owner to paste real statement content.

## Rules pointer

[`AGENTS.md`](AGENTS.md) is the source of truth for project scope, privacy, financial integrity, testing, licensing, and session close requirements. No files under `tests/samples/` may be read for output, edited, or committed. Use `Decimal` for money; do not silently alter values or weaken assertions. Do not start Milestone 2 task 2.

## Last verified

- Date: 2026-10-29.
- Current `HEAD`: `bdbf85f` (`Add Claude orchestrator handoff`); code is unchanged from verified code commit `d46ebae`.
- Clean worktree at `d46ebae`: **145 passed, 0 failed** using `.venv/bin/python -m pytest -q`.
- Clean-worktree sample command: `PYTHONPATH=<worktree-root> .venv/bin/python scripts/check_samples.py`; the guard/source check confirmed the worktree's `core/extraction.py` was imported. Counts (extracted/flagged/uncertain): **138/0/0, 101/0/0, 0/0/0**.
- No tests were rerun after the two docs-only commits `85eab91` and `bdbf85f`. The approved trailing-text design is not implemented.

## Current state

The project is a headless Python package. Milestone 1 supports statement extraction, normalization, Decimal balance checks, reporting, structural rejection, and `needs_ocr` handling. Milestone 2 task 1 masking types and contract tests exist; task 2 is not started.

## In flight

The working tree is clean. The pre-trailing-text WIP is preserved as `stash@{0}`: `pre-trailing-text-design`. Do not drop it. `tests/samples/` remains present and ignored; it was not included in the stash.

Verified backups:

- `/Users/amr/Documents/ChatGPT/Ai-Pre-wip-2026-10-29.patch` — 19,383 bytes; `git apply --check` passed against a clean worktree at the patch base.
- `/Users/amr/Documents/ChatGPT/Ai-Pre-wip-untracked-2026-10-29.tgz` — 5,340 bytes; `tar -tzf` passed and listed 5 paths, none under `tests/samples/`.

The stashed WIP includes the 16 pt alignment tolerance and 1.75x gap ratio; these constants must not be reintroduced. Earlier working-tree verification was **146 passed, 1 failed**, with sample counts **138/0/0, 101/1/0, 0/0/0**. The failing test was `test_document_proven_european_locale_resolves_thousands_amount`; scratch diagnosis traced it to the expanded alignment tolerance, not amount parsing or assignment.

The product owner approved the trailing-text design on 2026-10-28. The full requirements and approved single assertion edit are in `CLAUDE_HANDOFF.md`; perform that task only after restoring/reviewing the checkpoint. Expected final sample counts are **138/0/0, 101/2/0, 0/0/0**. Stop without committing if counts or row-hash expectations differ.

## Decisions pending

- No open decision blocks the approved trailing-text task. Any unexpected sample count or description-hash difference is a stop condition to report to the product owner.

## Next step

Claude should prompt Codex to continue from the verified backups and stash, following `CLAUDE_HANDOFF.md` test-first. Codex must report commit hashes, exact commands, clean-worktree verification, sanitized counts, and `git diff --stat` for review.

## Open cleanup items

- Move real samples outside the repository.
- Change `scripts/check_samples.py` to require a sample directory argument or environment variable, with no default inside the repository.
- Convert `SPEC.md` from RTF, including its kickoff prompt, to clean Markdown containing only the v1.1 specification.
- Test statements from other banks using owned or published samples, including one Arabic sample; never ask the user to paste real statement content.
- Add a Milestone 1 exit checklist.

## Do not do

- Never print, copy, log, or describe sample content; do not touch `tests/samples/`.
- Do not add dependencies, external AI calls, OCR, UI, API, database, queue, authentication, or payments without explicit approval.
- Do not use floats for money, silently alter uncertain values, weaken committed assertions, or start Milestone 2 task 2.
- State what was not verified or run in every handoff update.
