"""Run the bank-statement extractor over PDFs in tests/samples/.

Outputs one CSV per PDF under tests/samples/output/ and prints a compact summary.
The input samples are read-only and are never rewritten.
"""
from __future__ import annotations

import csv
from contextlib import redirect_stderr
from decimal import Decimal
import io
from pathlib import Path
import re
import tempfile
from collections import Counter

import pdfplumber

from core.extraction import extract_bank_statement
from core.extraction import _find_header, _group_lines
from core.validation import MoneyAmount, validate_balance

ROOT = Path(__file__).resolve().parents[1]
SAMPLES = ROOT / "tests" / "samples"
FIELDS = ("date", "description", "debit", "credit", "amount", "balance")


def detected_column_order(pdf_path: Path) -> str:
    try:
        with pdfplumber.open(str(pdf_path)) as pdf:
            for page in pdf.pages:
                words = page.extract_words(x_tolerance=2, y_tolerance=3, keep_blank_chars=False, use_text_flow=False)
                found = _find_header(_group_lines(words))
                if found:
                    return " | ".join(field for field, _center in found[0])
    except Exception:
        return "undetected"
    return "undetected"


def warning_types(warnings: list[str]) -> str:
    found: set[str] = set()
    for warning in warnings:
        lower = warning.casefold()
        if "ambiguous" in lower:
            found.add("ambiguous_columns")
        elif "image-only" in lower or "scanned" in lower:
            found.add("image_only_pdf")
        elif "malformed" in lower or "unreadable" in lower:
            found.add("malformed_pdf")
        elif "unsupported document type" in lower:
            found.add("unsupported_document_type")
        elif "header" in lower or "transaction rows" in lower:
            found.add("unsupported_layout")
        elif "uncertain" in lower:
            found.add("uncertain_value")
        elif "carried-forward" in lower or "brought-forward" in lower:
            found.add("forward_balance_mismatch")
        elif "balance" in lower:
            found.add("balance_warning")
        else:
            found.add("other_warning")
    return ",".join(sorted(found)) if found else "none"


def sequence_summary(result) -> str:
    indexes = [getattr(transaction, "source_index", None) for transaction in result.transactions]
    if not indexes:
        return "not_checked"
    if any(index is None for index in indexes):
        return "not_checked"
    normalized = [str(index).strip() for index in indexes]
    if len(set(normalized)) != len(normalized):
        return "duplicates"
    try:
        values = [int(index) for index in normalized]
    except ValueError:
        return "unrecognized"
    expected = set(range(min(values), max(values) + 1))
    return "pass" if set(values) == expected else "gaps"


def balance_summary(result) -> str:
    if result.balance_check is not None:
        difference = result.balance_check.difference
        if difference is None:
            return "not_checked"
        status = "pass" if result.balance_check.passed else "uncertain" if result.balance_check.rows_affecting else "fail"
        return f"{status}; difference_{difference}; rows_affecting_{result.balance_check.rows_affecting}"
    if result.opening_balance is None or result.closing_balance is None:
        return "not_checked"
    if not result.transactions:
        return "not_checked"
    if any(transaction.amount is not None for transaction in result.transactions):
        credits = [MoneyAmount(t.credit, "UNKNOWN") for t in result.transactions if t.credit is not None]
        debits = [MoneyAmount(t.debit, "UNKNOWN") for t in result.transactions if t.debit is not None]
        checked = validate_balance(
            opening=MoneyAmount(result.opening_balance, "UNKNOWN"),
            credits=credits,
            debits=debits,
            closing=MoneyAmount(result.closing_balance, "UNKNOWN"),
        )
    else:
        checked = validate_balance(
            opening=result.opening_balance,
            credits=[t.credit for t in result.transactions if t.credit is not None],
            debits=[t.debit for t in result.transactions if t.debit is not None],
            closing=result.closing_balance,
        )
    if checked.difference is None:
        return "not_checked"
    status = "pass" if checked.passed else "fail"
    difference = "zero" if checked.difference == 0 else "nonzero"
    return f"{status}; difference_{checked.difference}; rows_affecting_0"


def forward_summary(result) -> str:
    check = getattr(result, "forward_line_check", None)
    if check is None or check.pairs_checked == 0:
        return "not_checked"
    return f"{'pass' if check.passed else 'mismatch'}; pairs_{check.pairs_checked}; mismatches_{check.mismatches}"


def uncertain_reason_counts(result) -> str:
    """Classify uncertain rows using field state only; never emit cell content."""
    counts: Counter[str] = Counter()
    for transaction in result.transactions:
        reasons = set(getattr(transaction, "uncertainty_reasons", ()))
        if not reasons and not re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(transaction.date)):
            reasons.add("date_format")
        if reasons:
            counts.update(reasons)
    if result.report.rows_uncertain and not counts:
        counts["other"] = result.report.rows_uncertain
    return ",".join(f"{reason}:{count}" for reason, count in sorted(counts.items())) or "none"


def write_csv(path: Path, transactions, output_dir: Path) -> None:
    out_path = output_dir / f"{path.stem}.csv"
    with out_path.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=FIELDS)
        writer.writeheader()
        for transaction in transactions:
            writer.writerow({field: getattr(transaction, field) for field in FIELDS})


def main() -> None:
    pdfs = sorted(path for path in SAMPLES.glob("*.pdf") if path.is_file())
    if not pdfs:
        return
    print("sample | status | rows extracted/flagged/uncertain | uncertain reasons | column order | sequence | forward-line check | balance difference | warning types")
    # Content-bearing CSVs exist only inside this automatically deleted temp dir.
    with tempfile.TemporaryDirectory(prefix="ai-privacy-check-samples-") as temporary_output:
        output_dir = Path(temporary_output)
        for sample_number, path in enumerate(pdfs, start=1):
            # Keep dependency diagnostics out of stdout/stderr; only the sanitized
            # summary fields below are emitted. Extractor warnings remain classified.
            with redirect_stderr(io.StringIO()):
                result = extract_bank_statement(path)
                columns = detected_column_order(path)
            if result.status == "accepted":
                write_csv(path, result.transactions, output_dir)
            counts = f"{result.report.rows_extracted} / {result.report.rows_flagged} / {result.report.rows_uncertain}"
            print(
                f"sample_{sample_number} | {result.status} | {counts} | {uncertain_reason_counts(result)} | {columns} | "
                f"{sequence_summary(result)} | {forward_summary(result)} | "
                f"{balance_summary(result)} | {warning_types(list(result.warnings))}"
            )


if __name__ == "__main__":
    main()
