# Claude Session Handoff

Prepared 2026-10-29. Claude is the orchestrator for continuing this project. Read `AGENTS.md`, `HANDOFF.md`, `ACCEPTANCE.md`, `SPEC.md`, and `BUILD_PLAN.md` before acting; this file summarizes project history and the currently authorized task. Do not read, print, copy, or describe anything from `tests/samples/`.

## Project rules and scope

- Milestone 1 is the headless Python package in `core/`. Use Python 3.11+, pytest, pdfplumber, and `Decimal` for all money. No new dependencies, OCR, external AI calls, UI, API, database, auth, queue, payments, or Milestone 2 task 2.
- Never log or persist document contents outside temporary storage. Never silently change a financial value. Keep extracted, flagged, and uncertain row counts separate; counts can overlap.
- Use only invented synthetic fixture data. Preserve committed assertions except for the one test edit specifically approved below.
- The repo-local `AGENTS.md`, `HANDOFF.md`, `ACCEPTANCE.md`, plans, and this note are the source of truth. Do not touch `tests/samples/`.

## Accomplished

- Milestone 1 core: normalization, Decimal balance validation, reporting, PDF extraction, document/layout classification, Arabic text handling, OCR-needed/incomplete statuses, and generic Layout A and B extraction. Layout C rejects unsupported structures without partial rows.
- Synthetic coverage and held-out/generalization tests were added for locale/date inference, layout ambiguity, Arabic and RTL, numeric footers, trailing lines, and other extraction edge cases. `ACCEPTANCE.md` and `tests/held_out_generality_report.md` document support and limits.
- Milestone 2 planning and product-owner decisions are recorded in `MILESTONE_2_PLAN.md`. Milestone 2 task 1 public masking types and privacy contract tests exist; task 2 has not started.
- Key commits include `4d3a231` (masking public types and contract tests), `adfb909` (content-safe exception handling), `e7a962d` (generality hardening), `a5393b5` (numeric footers and detached trailing text), `d46ebae` (docs isolation and HEAD verification), and `85eab91` (corrected HEAD sample counts).

## Current repository state

- `HEAD` is `85eab91` (`Correct clean-HEAD sample counts in handoff`); its code base is `d46ebae`.
- Clean worktree at `d46ebae`, with `PYTHONPATH` set to the worktree root: **145 passed, 0 failed**; sample counts extracted/flagged/uncertain: **138/0/0, 101/0/0, 0/0/0**. The resolved extractor path was inside that temporary worktree.
- Current working tree has uncommitted changes in `ACCEPTANCE.md`, `CLAUDE.md`, `core/extraction.py`, `tests/held_out_generality_report.md`, `tests/make_generality_hardening_fixtures.py`, `tests/test_generality_hardening.py`, and modified/untracked synthetic files under `tests/fixtures/generality_hardening/`. This transfer note is also untracked.
- The previous working-tree run reported **146 passed, 1 failed** and sample counts **138/0/0, 101/1/0, 0/0/0**. The failing test is `test_document_proven_european_locale_resolves_thousands_amount`.
- Import-source diagnosis: running the checker without `PYTHONPATH` in the clean worktree used the editable install at the main working-tree `core/extraction.py`, which explains the **101/1/0** result. For clean-HEAD checks, explicitly set `PYTHONPATH` to the worktree root and verify `core.extraction.__file__` before running the checker.
- Scratch hunk diagnosis: the expanded 16-point description alignment tolerance at `core/extraction.py:577` causes the Layout A test's extra flagged row. Restoring the old 1-point tolerance alone makes the focused test pass. Reverting the gap-ratio hunk alone does not. This changes trailing-line classification, not amount parsing or assignment.
- The previous stash operation was interrupted and did not complete: `git stash list` was empty. The referenced patch `/private/tmp/Ai-Pre-uncommitted-2026-10-28.patch` is no longer present. The uncommitted work remains in the repository working tree. Do not reset or clean it.

## Currently approved task: trailing text, Milestone 1 only

The product owner approved the design on 2026-10-28. The task is still pending:

1. **Stash checkpoint first.** Run `git stash push --include-untracked -m "pre-trailing-text-design"`; verify the tree is clean and record the stash entry. Do not use `reset --hard` or `clean`. The prior attempt was interrupted, so perform it again before new edits.
2. Add a test-first guard to `scripts/check_samples.py`: print only the resolved `core.extraction` module path and fail if it resolves outside the repository root containing the script. Show the test before the code change.
3. Add optional `Transaction.trailing_text`: non-repr, content-bearing, never logged, and omitted from generic serialization like other content fields. Description-only lines below the final transaction must go into this field, never into the description and never be dropped. Mark the row flagged with reason `trailing_text`, not uncertain, and emit a content-free `trailing_text_lines:<count>` warning. Do not use alignment or gap-ratio thresholds to decide whether to capture them. Keep the unanchored numeric-footer fix and recognized-footer exclusions from `a5393b5`.
4. Four synthetic cases must retain visible text in `trailing_text`, leave descriptions unchanged, flag the row, and create no phantom row: disclaimer, wrapped final row, indented continuation, and far footer. Existing untracked synthetic fixture pairs are available in the current working tree.
5. **One approved committed-test edit only**, effective 2026-10-28: in `tests/test_generality_hardening.py` near line 122, replace the assertion that the wrapped final row's description alone is complete. Assert that description plus `trailing_text`, joined in source order, equals expected; also assert flagged, not uncertain, and no phantom transaction. Keep the old assertion as a comment with the reason. Do not change any other committed assertion.
6. Confirm `test_document_proven_european_locale_resolves_thousands_amount` passes.
7. Verify in a clean worktree at the new commit, with `PYTHONPATH` set to its root and the new guard confirming the module path. Full suite must be reported. Sample counts must be **138/0/0, 101/2/0, 0/0/0**; stop without committing if any differ.
8. Compare per-row hashes for sample descriptions plus captured trailing text against `e7a962d^`, without printing content. Expected: row 38 matches; row 101 differs only because previously dropped trailing text is now preserved. Any other difference means stop and explain.
9. Update `ACCEPTANCE.md`, `tests/held_out_generality_report.md`, and `HANDOFF.md`. Record history using row indices only, explain that aligned and detached trailing text are not distinguished, and tell downstream consumers to read `trailing_text` together with `description`. Update Last verified/In flight with the verified HEAD, counts, stash entry, patch path if one is regenerated, and work not verified.
10. Commit explicit paths only with `Keep trailing text in a separate flagged field instead of guessing`. Do not push.

Do not reintroduce the 16-point tolerance or 1.75x gap constant. Do not start Milestone 2 task 2.

## Start prompt for Claude

Continue the approved trailing-text task in `CLAUDE_HANDOFF.md`. First verify the current status and complete the specified stash checkpoint. Then follow the test-first steps exactly. Do not touch `tests/samples/`, expose document content, add dependencies, weaken assertions, or start Milestone 2 task 2. Stop without committing if any stated sample-count or description-hash expectation fails.
