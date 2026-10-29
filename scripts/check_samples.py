"""Print content-free extraction counts for PDFs in an explicit sample directory."""
from __future__ import annotations

import argparse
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


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    add_sample_directory_argument(parser)
    arguments = parser.parse_args(argv)
    sample_dir = resolve_sample_directory(parser, arguments.sample_dir)
    print_and_validate_extraction_path(extraction_module, ROOT)

    pdfs = sorted(path for path in sample_dir.glob("*.pdf") if path.is_file())
    for file_index, path in enumerate(pdfs, start=1):
        result = extract_bank_statement(path)
        report = result.report
        print(
            f"{file_index} rows_extracted={report.rows_extracted} "
            f"rows_flagged={report.rows_flagged} rows_uncertain={report.rows_uncertain}"
        )


if __name__ == "__main__":
    main()
