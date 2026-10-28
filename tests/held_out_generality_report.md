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
| `scanned_image` | unsupported_document_type | 0 / 0 | 0 | not checkable | no |
| `headerless_valid` | unsupported_document_type | 0 / 3 | 0 | not checkable | no |

The held-out tests report **8 passed, 2 expected failures**. Arabic RTL headers are not recognized. Scanned PDFs are rejected with an image-only warning but do not yet return the requested `needs_ocr` status. The valid headerless statement takes the allowed rejection path and emits no rows.
