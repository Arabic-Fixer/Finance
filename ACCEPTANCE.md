# Milestone 1 Acceptance

## Verification

Run the suite from the repository root with:

```sh
.venv/bin/python -m pytest -q
```

Verified in a clean worktree at code commit `249e569`: **158 passed, 0 failed** using `PYTHONPATH=/private/tmp/aipre-verify-249e569 /Users/amr/Documents/ChatGPT/Ai-Pre/.venv/bin/python -m pytest -q` from `/private/tmp/aipre-verify-249e569`.

Run tests with `.venv/bin/python -m pytest` (or `.venv/bin/python -m pytest -q` for quiet output), not system `python3`.

Real-sample counts and row-hash comparisons are **UNVERIFIED** for this closeout. The checker now prints sanitized counts only and does not write CSV files. To verify locally, create detached worktrees for the new code and comparison base, then run:

```sh
git worktree add --detach /private/tmp/aipre-current 249e569
git worktree add --detach /private/tmp/aipre-before 'e7a962d^'
SAMPLES_DIR="$HOME/private-samples" PYTHONPATH=/private/tmp/aipre-current /Users/amr/Documents/ChatGPT/Ai-Pre/.venv/bin/python /private/tmp/aipre-current/scripts/check_samples.py
SAMPLES_DIR="$HOME/private-samples" PYTHONPATH=/private/tmp/aipre-current /Users/amr/Documents/ChatGPT/Ai-Pre/.venv/bin/python /private/tmp/aipre-current/scripts/sample_row_hashes.py > /private/tmp/current-rows.raw
SAMPLES_DIR="$HOME/private-samples" PYTHONPATH=/private/tmp/aipre-before /Users/amr/Documents/ChatGPT/Ai-Pre/.venv/bin/python /private/tmp/aipre-before/scripts/sample_row_hashes.py > /private/tmp/before-rows.raw
tail -n +2 /private/tmp/current-rows.raw > /private/tmp/current-rows.hashes
tail -n +2 /private/tmp/before-rows.raw > /private/tmp/before-rows.hashes
diff -u /private/tmp/before-rows.hashes /private/tmp/current-rows.hashes
```

Expected count rows are **138/0/0**, **101/2/0**, and **0/0/0**. Expected hash comparison: row 38 matches, row 101 differs only because a formerly excluded line is preserved in `trailing_text`. These are expectations, not verified results. Remove the temporary worktrees afterwards with `git worktree remove`.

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
- Description-only lines below the final transaction on every page are retained separately in the non-repr `Transaction.trailing_text` field, and that row is flagged with reason `trailing_text` (not uncertain for this reason alone). A content-free `trailing_text_lines:<count>` warning reports the number of retained lines. Downstream consumers must read `trailing_text` together with `description`.
- Structural footer exclusions run before trailing-text capture: a line below a balance line is excluded, as is a matching text line repeated at the same normalized position on at least two pages.
- Product-owner decision dated 2026-10-29: trailing-line capture applies to the final transaction on every page, after those structural footer exclusions.
- Aligned and detached trailing text are not distinguished: both are retained in `trailing_text` and flagged. This avoids silently appending or dropping text, but callers must review the separate field.
- Layouts with overlapping columns, rotated tables, or multiple side-by-side tables are not fully supported; shifted headerless maps and rotated tables are rejected, while an ambiguous side-by-side mapping may emit rows only with all emitted rows flagged and a warning.
- A row with duplicate debit-mapped headers and no credit header is surfaced as an ambiguous column mapping and all emitted rows are flagged for review.
- The flagged-versus-uncertain policy is documented above; flagged and uncertain counts remain separate and may overlap.

## Trailing-text history (indices only)

Previously recorded history identifies row 101 as silently changed by `e7a962d` and row 38 as a continuation line excluded by `a5393b5`. The current design retains below-row lines in `trailing_text`; hash verification against `e7a962d^` remains **UNVERIFIED** until the product owner runs the local comparison. Expected sanitized sample counts are **138/0/0**, **101/2/0**, and **0/0/0**; these are expectations, not verified results for this closeout.

The product owner approved the wrapped-final-row assertion update effective 2026-10-28 and the detached-final-text assertion update effective 2026-10-29. No other committed assertion was changed.
