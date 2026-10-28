# AI Privacy Toolbox — Repository and Build Plan

## Proposed repository structure

```text
.
├── AGENTS.md
├── BUILD_PLAN.md
├── SPEC.md
├── core/                         # Headless Python package (Milestone 1)
│   ├── __init__.py
│   ├── extraction.py              # Digitally generated bank statement PDFs
│   ├── normalization.py           # Dates, digits, separators; preserve values
│   ├── validation.py              # Balance equation and explained results
│   └── report.py                  # Extracted / flagged / uncertain counts
├── tests/
│   ├── make_fixtures.py           # Generate synthetic PDFs and expected JSON
│   ├── fixtures/                  # Generated PDFs and matching expected JSON
│   ├── test_extraction.py
│   ├── test_normalization.py
│   ├── test_validation.py
│   └── test_report.py
├── frontend/                      # Later: React + TypeScript + Vite
├── backend/                       # Later: FastAPI
├── worker/                        # Later: Celery or equivalent
└── docker/                        # Later: local/container deployment
```

Milestone 1 does not require files or code under `frontend/`, `backend/`, `worker/`, or `docker/`; retain them as planned top-level locations only if useful to establish the monorepo skeleton.

## Milestone 1 — Headless Python financial-document core

1. **Set up the package and test environment** — establish the root `core/` Python package, Python version, dependency configuration, pytest, and root test command. Use `pdfplumber` (MIT) for extraction. Do not add PyMuPDF (AGPL) without the product owner's approval after a licensing decision.
2. **Generate synthetic fixtures** — create `tests/make_fixtures.py` using ReportLab to generate 8–10 synthetic digitally generated bank statement PDFs and a matching expected JSON for each with true transactions and opening/closing balances. Use `arabic-reshaper` and `python-bidi` for Arabic fixture text. Include single-page, multi-page, wrapped descriptions, repeated headers, separate debit/credit columns, signed-amount column, Arabic-only, mixed Arabic/English, Arabic-Indic digits, negative amounts, and one incorrect closing balance. Also create one malformed PDF and one image-only (scanned-style) PDF that must be rejected with a clear warning. Fixtures must contain fabricated data only.
3. **Write tests before core implementation** — add extraction, normalization, validation, and report tests against the fixture expectations and agreed behavior. Report categories are separate counts and allow flagged/uncertain overlap. Run pytest at this point and capture the expected failing output because `core/` is not implemented yet.
4. **Implement normalization, then test** — implement date, Arabic-Indic digit, and decimal/thousands-separator normalization while preserving underlying financial values. Ambiguous interpretations must remain flagged as uncertain. Run the relevant tests and full suite; record results before moving on.
5. **Implement validation, then test** — implement the opening balance + credits - debits = closing balance check using `Decimal`, with an explained failure and a pass note stating that agreement does not prove completeness. Run the relevant tests and full suite.
6. **Implement report, then test** — implement the report object with separate extracted, flagged, and uncertain row counts; a row may be counted in both flagged and uncertain. Run the relevant tests and full suite.
7. **Implement extraction, then test** — implement `extract_bank_statement(pdf_path)` with `pdfplumber` for digitally generated PDFs, returning transactions and warnings. Reject malformed and image-only/scanned-style PDFs with clear warnings. Run relevant tests and the full suite.
8. **Review privacy and financial integrity** — inspect logs, exceptions, temporary handling, and fixtures for document-content leakage; confirm all money paths use `Decimal` and ambiguous cases are reported rather than guessed.
9. **Run and document acceptance checks** — run pytest, record the result, and document supported PDF assumptions and known extraction limits. Do not claim completeness based only on a successful balance check.

## Later milestones (approved order)

1. **Milestone 1:** Headless Python package in `core/` as scoped above.
2. **Milestone 2:** Masking and pseudonymization with a user review step.
3. **Milestone 3:** CSV/Excel input and AI-ready exports.
4. **Milestone 4:** FastAPI + job queue + temporary storage with expiry and deletion.
5. **Milestone 5:** Bilingual Arabic/English RTL frontend.
6. **Milestone 6:** Beta hardening.

## Reordering versus the specification

The specification's roadmap places the bilingual interface, upload workflow, API, job queue, and temporary storage in Milestone 1. At the user's direction, this plan moves those web-platform pieces later and makes Milestone 1 a headless Python extraction, normalization, validation, and reporting package; the later milestone order follows the user's stated sequence.

## Open questions genuinely left undecided by the specification

- Which Python version and dependency/environment manager should the project standardize on?
- Which digitally generated bank-statement PDF layouts and geographic/bank formats must the first extractor support? The spec lists a representative test corpus but does not define a bank/layout coverage target.
- How should the core distinguish a row that is flagged from one that is uncertain? The date-uncertainty case is decided; other cases remain open. Current behavior is documented in [ACCEPTANCE.md](ACCEPTANCE.md).
- Which date and numeric locale interpretations should be considered supported in the first release, and what exact ambiguity policy should apply when formats are indistinguishable?
- What currency conversion/rounding policy applies to balance validation when a statement mixes currencies or precision? The spec requires multiple-currency testing but does not define conversion or rounding behavior.
- What is the expected public Python API and error behavior for unreadable, encrypted, malformed, or unsupported PDFs?
- What exact privacy/retention policy will be adopted for later server-side milestones? The spec labels one-hour download availability as a proposal and does not set a final retention window or deletion guarantees.
- Which deployment jurisdiction, applicable privacy-law scope, and compliance requirements will govern launch? The spec calls for assessment but does not select a jurisdiction or make a compliance determination.
