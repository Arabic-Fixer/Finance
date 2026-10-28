# AI Privacy Toolbox — Agent Handoff

## Read first

Before changing the repository, read [`AGENTS.md`](AGENTS.md), [`SPEC.md`](SPEC.md), and [`BUILD_PLAN.md`](BUILD_PLAN.md). `AGENTS.md` contains binding privacy, financial-integrity, and implementation rules. The user's approved order remains: headless core first; later masking/review, CSV/Excel and exports, API/queue/temp storage, bilingual RTL frontend, then beta hardening.

## Current repository state

This is currently a headless Python package. The core lives in `core/` and provides:

- Normalization for dates, Arabic-Indic digits, locale separators and signs, with ambiguous interpretations surfaced as uncertainty.
- Decimal-based balance validation with an exact difference and a note that a passing check does not prove completeness.
- Separate extracted, flagged and uncertain counts; flagged and uncertain can overlap.
- PDF extraction using `pdfplumber` (MIT). Do not add PyMuPDF (AGPL) without the user's licensing approval.
- Structural rejection for unsupported documents and a `needs_ocr` result for image-only PDFs. OCR is not implemented.
- English and Arabic header synonyms in `core/config/header_synonyms.json`, RTL text handling, and uncertainty warnings when text order is ambiguous.
- Generic Layout A ledger and Layout B statement support, plus unsupported-document rejection (Layout C).

The latest tracked commit shown at handoff is `6c87954` (`Cover OCR page mixes and Arabic text order`). The last full-suite result reported in the conversation was **111 passed** after that commit. Do not treat this as a fresh test run; run the suite before relying on it.

The real PDFs in `tests/samples/` are local-only and gitignored. Never edit them, copy their contents into fixtures or logs, or print sample descriptions, names, identifiers, dates, or amounts. The local sample checker is `scripts/check_samples.py`; keep its output sanitized. Synthetic regression fixtures belong in `tests/fixtures/` and must use invented data only.

## Supported layout behavior

- **Layout A, ledger:** header-based mapping for columns including A/N, date, reason, branch, value, transaction number and a European amount with trailing D/C. Rows are newest-first, preserve source sequence indices, and may have no running balance. Document-level date/locale inference is not carried across documents. Ambiguous values remain flagged. Sequence gaps/duplicates and balance differences are reported.
- **Layout B, statement:** header-based date/transaction/optional branch/signed-amount/value-date mapping. Yearless dates use the statement period; unresolved years are flagged. Carried-forward and brought-forward lines are excluded from transactions and compared. Wrapped descriptions are joined.
- **Layout C, unsupported structure:** requires a repeated transaction table with date and amount structure. No partial rows may be emitted for unsupported documents. Image-only PDFs return `needs_ocr` with zero rows; a mixed text/image document must be marked incomplete, never as a passing balance check.

Held-out synthetic fixtures and the current regression suite are in `tests/fixtures/` and `tests/`. The held-out report is `tests/held_out_generality_report.md`. Do not weaken existing assertions to make a parser change pass.

## Environment and tests

The project requires Python **3.11 or newer**; the available project environment has Python 3.12. Dependencies are in `pyproject.toml`.

```sh
.venv/bin/python -m pytest
```

To regenerate synthetic fixtures, use the applicable `tests/make_*.py` generator. Review its expected JSON and run focused tests plus the full suite after parser changes. The sample PDFs remain untracked and should never be used as committed fixtures.

## Local spot-check artifact

A local-only spot-check utility for sample_2 is in the gitignored `tests/samples/output/` directory:

- `spot_check_sample_2.py` selects first/last rows, rows around forward-balance lines, any December/January rows, one wrapped row, then middle-of-page rows until there are at least 12.
- `build_spot_check.mjs` creates the workbook using the bundled `@oai/artifact-tool` runtime.
- `spot_check_sample_2.xlsx` is the generated sheet. It includes page number, global row index, normalized date, signed amount, value date, year status and selection criterion.

The utility is local-only and ignored by Git. It derives values from the sample PDF and must not be committed or printed. Its current sample-specific count summary was: 1 first row, 1 last row, 4 rows around the forward line, no December/January rows, 1 wrapped-description row, 1 page break, 1 wrapped row found, 6 added middle-page rows, 12 total sheet rows. These are observations of the local sample, not parser guarantees.

## Working rules for the next agent

- Do not begin a new feature until the user requests it; the current approved parser work is Layout C plus Arabic/OCR edge coverage.
- Use test-first changes and preserve all existing test assertions. If a test appears wrong, stop and explain before changing it.
- Keep changes small and commit only when the user asks for commits or the active instruction requires one. Never commit anything under `tests/samples/`.
- Do not add UI, API, queue, database, authentication, payments, OCR, or external AI calls without explicit authorization.
- Use `Decimal` for all monetary logic. Never silently alter, infer, or discard an uncertain financial value.
- Do not expose document contents in terminal output, logs, fixtures, comments, commit messages or reports. State assumptions or ask when requirements are ambiguous.
