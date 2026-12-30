# AI Privacy Toolbox

Extracts and validates transactions from digitally generated financial statements (Arabic and English), preparing data for safer AI use.

## Features

- Coordinate-based PDF parsing with pdfplumber
- Decimal-safe handling of money values
- Flags ambiguous or extra text for review
- Synthetic PDF regression tests (158 passing)

## Run the tests

```sh
pip install -e ".[test]"
pytest
```

## Status

Extraction is complete. Masking is in progress. There is no AI model integration or frontend yet. Scanned PDFs are not supported.

Built with AI coding agents (Claude, Codex) under my direction and review.
