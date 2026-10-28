# Milestone 1 Acceptance

## Verification

Run the suite from the repository root with:

```sh
.venv/bin/python -m pytest -q
```

Verified during this closeout: **145 passed, 0 failed**.

Run tests with `.venv/bin/python -m pytest` (or `.venv/bin/python -m pytest -q` for quiet output), not system `python3`.

The sanitized real-sample checker completed successfully with extracted/flagged/uncertain counts of **138/0/0**, **101/0/0**, and **0/0/0** for its three inputs. It writes any content-bearing CSV only inside an automatically deleted system temporary directory. The sample files are not modified.

## Document support

- **Layout A — ledger:** supported when a recognizable transaction table can be mapped from its headers. It handles source sequence values, signed European amounts with trailing debit/credit markers, document-level locale/date inference, and order-independent balance checking.
- **Layout B — statement:** supported when a recognizable date/description/amount table is found. Optional branch columns and signed amounts are supported. Yearless dates are resolved only when the statement period yields one valid date. Carried/brought-forward lines are excluded from transactions and compared.
- **Layout C — unsupported documents:** documents without a repeated transaction-table structure are rejected with `unsupported_document_type`, zero transaction rows, and no partial output.
- **Scanned PDFs:** image-only or negligible-text PDFs return `needs_ocr` with zero rows; OCR is not implemented. A document with usable text pages and an image-only page is marked `incomplete`, and its balance check is never presented as a pass.

The extractor uses `pdfplumber` and requires a usable PDF text layer. It does not guarantee completeness. Header synonyms are configurable; a recognized column mapping carries across headerless continuation pages only while the columns remain aligned. A shifted inherited map is rejected without partial rows. Ambiguous mappings and text order are surfaced for review. Date and numeric locale inference is per document and is not carried between documents. Unresolved yearless dates retain the original date value and are marked uncertain.

## Reporting and financial integrity

Extracted, flagged, and uncertain row counts are independent and may overlap. A row is flagged for ambiguous column mapping, uncertain transaction/value date, uncertain debit/credit/amount/running balance, or uncertain Arabic text order. Uncertainty counts apply to uncertain dates, monetary parsing, and text order; an ambiguous column map can be flagged without being uncertain. **Date-uncertain rows are both flagged and uncertain; this policy was approved by the product owner on 2026-10-28.**

Money parsing, normalization, and balance arithmetic use `Decimal`; ambiguous extracted monetary cells retain their source text in `Transaction.raw_amounts` while withholding an untrusted numeric value. Balance validation reports an exact difference when checkable and explains failures. A passing balance check does not prove that every transaction was extracted correctly.

## Known limits and assumptions

**Known limitation:** With deterministic rules and caller-supplied dictionaries only (no NER), unseen personal and organization names are **not detected**. Milestone 2 provides pseudonymization, not anonymization; it must never be described as complete or guaranteed. Milestone 2 task 12 accuracy figures come from a synthetic English/Arabic corpus and are not real-world accuracy. National/tax-ID detection is limited to verified validators (currently only the Saudi national ID/Iqama); candidates for other countries remain uncertain unless and until their validators are verified.

- Only digitally generated PDFs with usable text are supported; scanned-image OCR, CSV/Excel input, and exports beyond the current diagnostic tooling are outside this milestone.
- Layout support is structural and header-driven, not a promise to support every bank, language variant, or PDF table design.
- Yearless dates require a statement period that resolves the date uniquely. Otherwise the original yearless value is retained and flagged for review.
- Locale conventions are inferred from the current document only. Ambiguous or malformed values are not silently guessed.
- A balance equation can detect some extraction problems but cannot establish transaction completeness or correctness.
- An unrecognized numeric value on an unanchored line inside a financial cell is withheld from monetary parsing and balance arithmetic, retained in `raw_amounts`, and its row is flagged and uncertain.
- Detached trailing text below the final row is excluded from the description and reported with a content-free `unattached_text_lines:<count>` warning. It does not create a transaction.
- Trailing text aligned with the body-description start and within 1.5 times the median table line spacing is appended to the final description and flagged with reason `trailing_text`; the row is not uncertain. This geometry cannot distinguish an aligned disclaimer from a legitimate wrapped description, so both are flagged and retained for review.
- Layouts with overlapping columns, rotated tables, or multiple side-by-side tables are not fully supported; shifted headerless maps and rotated tables are rejected, while an ambiguous side-by-side mapping may emit rows only with all emitted rows flagged and a warning.
- A row with duplicate debit-mapped headers and no credit header is surfaced as an ambiguous column mapping and all emitted rows are flagged for review.
- The flagged-versus-uncertain policy is documented above; flagged and uncertain counts remain separate and may overlap.
