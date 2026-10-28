# Held-out generality results

All documents in this report are synthetic. “Rows” is extracted / expected.

| Fixture | Status | Rows extracted / expected | Flagged | Balance check | Silent wrong values |
|---|---|---:|---:|---|---|
| `separate_columns` | accepted | 3 / 3 | 0 | pass, difference 0.00 | no |
| `separate_columns_headerless_page2` | accepted | 3 / 3 | 0 | pass, difference 0.00 | no |
| `iso_dot_decimal` | accepted | 3 / 3 | 0 | pass, difference 0.00 | no |
| `dotted_two_digit_year` | accepted | 3 / 3 | 0 | pass, difference 0.00 | no |
| `arabic_rtl` | unsupported_document_type | 0 / 3 | 0 | not checkable | no |
| `parentheses_negative` | accepted | 3 / 3 | 0 | pass, difference 0.00 | no |
| `no_balances` | accepted | 3 / 3 | 0 | not checkable | no |
| `scanned_image` | needs_ocr | 0 / 0 | 0 | not checkable | no |
| `scanned_negligible_text` | needs_ocr | 0 / 0 | 0 | not checkable | no |
| `headerless_valid` | unsupported_document_type | 0 / 3 | 0 | not checkable | no |

The held-out tests report **9 passed, 1 expected failure**. Scanned PDFs with no text layer and with negligible text-layer coverage both return `needs_ocr` with zero rows. Arabic RTL headers remain an expected failure. The valid headerless statement takes the allowed rejection path and emits no rows.
