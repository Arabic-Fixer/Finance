# Held-out generality results

All documents in this report are synthetic. “Rows” is extracted / expected.

| Fixture | Status | Rows extracted / expected | Flagged | Balance check | Silent wrong values |
|---|---|---:|---:|---|---|
| `separate_columns` | accepted | 3 / 3 | 0 | pass, difference 0.00 | no |
| `separate_columns_headerless_page2` | accepted | 3 / 3 | 0 | pass, difference 0.00 | no |
| `iso_dot_decimal` | accepted | 3 / 3 | 0 | pass, difference 0.00 | no |
| `dotted_two_digit_year` | accepted | 3 / 3 | 0 | pass, difference 0.00 | no |
| `arabic_rtl` | accepted | 3 / 3 | 0 | not checkable | no |
| `arabic_headers_western` | accepted | 3 / 3 | 0 | pass, difference 0.00 | no |
| `arabic_headers_indic` | accepted | 3 / 3 | 0 | pass, difference 0.00 | no |
| `arabic_mixed_ltr` | accepted | 3 / 3 | 0 | pass, difference 0.00 | no |
| `arabic_rtl_columns` | accepted | 3 / 3 | 0 | pass, difference 0.00 | no |
| `arabic_uncertain_order` | accepted | 3 / 3 | 3 | pass, difference 0.00 | no |
| `parentheses_negative` | accepted | 3 / 3 | 0 | pass, difference 0.00 | no |
| `no_balances` | accepted | 3 / 3 | 0 | not checkable | no |
| `scanned_image` | needs_ocr | 0 / 0 | 0 | not checkable | no |
| `scanned_negligible_text` | needs_ocr | 0 / 0 | 0 | not checkable | no |
| `headerless_valid` | unsupported_document_type | 0 / 3 | 0 | not checkable | no |

The held-out tests pass without expected failures. Arabic RTL and mixed Arabic/English descriptions match the logical expected text. The Arabic row whose order cannot be determined preserves its source text, flags all three rows, and still computes the balance. Scanned PDFs with no text layer and negligible text-layer coverage return `needs_ocr` with zero rows. The valid headerless statement takes the allowed rejection path and emits no rows.
