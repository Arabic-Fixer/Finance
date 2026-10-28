# AI Privacy Toolbox — Agent and Contributor Guidance

## Product scope and milestone direction

AI Privacy Toolbox prepares financial documents for safer AI use. The product supports Arabic and English, including RTL presentation in a later milestone. The current approved work is Milestone 1: a headless Python package in `core/` for extracting digitally generated bank statement PDFs, normalizing values, validating balances, and reporting extraction quality. Do not implement later milestones until they are approved.

The product specification's roadmap starts with the bilingual web foundation. The user has explicitly reordered development: Milestone 1 is the headless Python core, followed by masking, CSV/Excel and exports, the web service, the frontend, and beta hardening. Follow the user's ordering.

## Stack decisions

- **Milestone 1 package:** Python 3.11 or newer package at repository root under `core/`; pytest for tests. Use Python `Decimal` for every monetary value and preserve source representations sufficiently to avoid silently changing financial values.
- **PDF extraction:** use `pdfplumber` (MIT) for digitally generated PDFs in Milestone 1. Scanned-PDF OCR is excluded and image-only PDFs must be rejected with a clear warning. Do not add PyMuPDF (AGPL) unless the product owner approves it after a licensing decision.
- **Testing:** pytest. Write tests before implementation, using synthetic fixtures under `tests/fixtures`; never commit real personal or financial documents.
- **Later milestones:** the broader planned stack remains React + TypeScript + Vite frontend, FastAPI backend, Celery or equivalent queue, Redis or suitable broker, PostgreSQL for operational metadata, and private temporary storage with automatic expiry. These are not part of Milestone 1.
- **AI integration:** no external AI API calls anywhere in the codebase. The product spec permits external provider use only in a future explicitly authorized feature; the user's rule is stricter and governs this project.
- **Temporary document data:** document contents and content-bearing intermediates must not be logged or persisted outside temporary storage. Milestone 1 should process fixture/input paths without adding persistent document storage.

## Coding conventions

- Keep `core/` headless and focused on extraction, normalization, validation, and report/domain types. Do not add UI, HTTP/API, queue, database, authentication, or payment code in Milestone 1.
- Prefer small, typed modules and deterministic, testable functions. Keep PDF I/O separate from normalization and balance-validation logic.
- Parse money into `Decimal`; never use `float` for monetary data. Use decimal strings for any future JSON boundary.
- Normalize dates, Arabic-Indic digits, and decimal/thousands separators without changing underlying financial values. If interpretation is ambiguous, preserve the source value and report uncertainty instead of guessing or silently rewriting it.
- Every extraction/report output must include rows extracted, rows flagged, and rows uncertain as separate counts. A row may be both flagged and uncertain, so the flagged and uncertain counts can overlap; do not force them into exclusive categories.
- Balance validation must explain a failed check. A passing balance check must carry a clear note that it does not prove every transaction was extracted correctly.
- Never put document content in logs, traces, errors, analytics, or committed fixtures. Use synthetic data and opaque identifiers where identifiers are needed.
- Record assumptions and unresolved requirements in documentation; ask the product owner or state the assumption rather than guessing.
- Repository documentation is the single source of truth for coding agents. Do not read, create, edit, or reference orchestration notes kept outside the repository (for example, any `ORCHESTRATOR_*` file).

## How to run tests

From the repository root, create/use the Python 3.11+ virtual environment and install the test extra, then run:

```sh
python3.12 -m venv .venv
.venv/bin/python -m pip install -e '.[test]'
.venv/bin/python -m pytest
```

Milestone 1 must configure a reproducible Python environment and pytest command. Tests are written before implementation and use only synthetic fixtures in `tests/fixtures`. Do not claim tests passed unless they were run and passed.

## Non-negotiable rules

1. Never log or persist document contents outside temporary storage.
2. Never alter a financial value silently; flag uncertainty instead.
3. Use `Decimal` for all money, never `float`.
4. No external AI API calls anywhere in the codebase.
5. Every output reports rows extracted / flagged / uncertain.
6. If something is ambiguous, state your assumption or ask the product owner; do not guess.

## Session close protocol

At the end of every task, before the final commit, update `HANDOFF.md` to:

1. Refresh the **Last verified** block with the date, the code `HEAD` commit hash verified, the full-suite result and exact command used, and sanitized sample counts from `scripts/check_samples.py` whenever extraction changed.
2. Refresh **In flight** and **Next step**, including uncommitted changes, stopped work, and unanswered decisions.
3. Record every product-owner decision given during the task in the relevant plan, `ACCEPTANCE.md`, or `HANDOFF.md`, with its date. Record every approved change to a committed assertion.
4. List open questions that need the product owner.
5. Include no document content: report counts, row indices, hashes, and file paths only.
6. State what was not verified or run.

Commit this handoff update with the task work, or as its own documentation commit. Keep `HANDOFF.md` concise and agent-neutral; use `ACCEPTANCE.md` or the relevant plan for detail.
