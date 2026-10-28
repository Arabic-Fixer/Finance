# Agent Handoff

## Read first

Read [`AGENTS.md`](AGENTS.md), [`SPEC.md`](SPEC.md), [`BUILD_PLAN.md`](BUILD_PLAN.md), and [`ACCEPTANCE.md`](ACCEPTANCE.md) before repository work. [`ORCHESTRATOR_HANDOFF.md`](ORCHESTRATOR_HANDOFF.md) exists for an orchestrating agent; read it when coordinating work across tasks or agents.

## Rules pointer

[`AGENTS.md`](AGENTS.md) is the source of truth for project scope, privacy, financial integrity, testing, licensing, and the session close protocol. Preserve committed assertions, use synthetic fixtures, and ask or record an assumption when requirements are ambiguous.

## Last verified

- Date: 2026-10-28.
- Code `HEAD` verified: `a5393b5557a9db0843310e957c66d275725ef99c`.
- Full suite: **146 passed, 1 failed** with `.venv/bin/python -m pytest -q`. The failure is `tests/test_layout_a_contracts.py::test_document_proven_european_locale_resolves_thousands_amount`.
- Sanitized sample check: `scripts/check_samples.py` reported `138/0/0`, `101/1/0`, `0/0/0` (extracted/flagged/uncertain).
- The suite and sample check were run against the working tree, which contains uncommitted changes; only `HEAD` above is committed.
- Not verified: a clean-checkout run, focused tests after the approved trailing-text design, or the approved design itself.

## Current state

The project is a headless Python package. Milestone 1 supports generic statement extraction, normalization, Decimal balance checks, reporting, structural rejection, and `needs_ocr` status handling. Milestone 2 task 1 public masking types and contract tests exist; do not start task 2 without a request.

The working tree contains uncommitted changes in `ACCEPTANCE.md`, `core/extraction.py`, `tests/held_out_generality_report.md`, `tests/make_generality_hardening_fixtures.py`, `tests/test_generality_hardening.py`, and synthetic files under `tests/fixtures/generality_hardening/`. No files under `tests/samples/` may be edited or committed.

## In flight

The product owner approved a trailing-text design on 2026-10-28: preserve description-only lines below the final transaction in a non-repr `Transaction.trailing_text` field, flag the row with `trailing_text`, and do not append those lines to the description or mark them uncertain. The content-free warning counts captured lines. The unanchored numeric-footer handling and recognized-footer exclusions remain in scope.

Implementation is stopped because committed assertion `tests/test_generality_hardening.py:122` requires the final description to grow. The approved design requires the description to remain unchanged. The assertion has not been edited. The working-tree parser/test changes are uncommitted and the latest full suite has one failure; review those changes before proceeding.

## Decisions pending

- Product-owner direction is needed on whether the committed assertion at `tests/test_generality_hardening.py:122` may be changed to test the approved `trailing_text` contract.
- No other unanswered product-owner decision is recorded here.

## Next step

Resolve the assertion conflict explicitly. Then continue test-first with the approved trailing-text design, rerun the full suite and sanitized sample checker, update verification records, and commit only when authorized.

## Do not do

- Never read out, print, log, copy, or commit real document content; do not edit or commit anything under `tests/samples/`.
- Do not add external AI calls, OCR, UI, API, database, queue, authentication, or payment functionality without explicit approval.
- Do not use floats for money or silently change, infer, or drop uncertain financial values.
- Do not weaken committed assertions. Stop and explain if an assertion conflicts with requested behavior.
