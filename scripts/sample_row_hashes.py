"""Print row indices and SHA-256 hashes without exposing extracted text."""
from __future__ import annotations

import argparse
import hashlib
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
root_string = str(ROOT)
if root_string in sys.path:
    sys.path.remove(root_string)
sys.path.insert(0, root_string)

import core.extraction as extraction_module
from core.extraction import extract_bank_statement
from scripts._sample_tools import (
    add_sample_directory_argument,
    print_and_validate_extraction_path,
    resolve_sample_directory,
)


def _row_text(transaction) -> str:
    parts = [str(transaction.description or "")]
    trailing = getattr(transaction, "trailing_text", None)
    if isinstance(trailing, str):
        if trailing:
            parts.append(trailing)
    elif trailing:
        parts.extend(str(part) for part in trailing if part)
    return " ".join(parts)


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    add_sample_directory_argument(parser)
    arguments = parser.parse_args(argv)
    sample_dir = resolve_sample_directory(parser, arguments.sample_dir)
    print_and_validate_extraction_path(extraction_module, ROOT)

    pdfs = sorted(path for path in sample_dir.glob("*.pdf") if path.is_file())
    for file_index, path in enumerate(pdfs, start=1):
        result = extract_bank_statement(path)
        for row_index, transaction in enumerate(result.transactions, start=1):
            digest = hashlib.sha256(_row_text(transaction).encode("utf-8")).hexdigest()
            print(f"{file_index} {row_index} {digest}")


if __name__ == "__main__":
    main()
