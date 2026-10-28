"""Synthetic regressions for extraction layouts that can silently fail."""

import json
from decimal import Decimal
from pathlib import Path

import pytest

from core.extraction import extract_bank_statement


FIXTURES = Path(__file__).parent / "fixtures" / "generality_hardening"


def load_expected(name):
    return json.loads((FIXTURES / f"{name}.expected.json").read_text(encoding="utf-8"))


def values_match(actual, expected):
    fields = ("date", "description", "debit", "credit", "balance")
    if len(actual) != len(expected):
        return False
    for got, want in zip(actual, expected):
        for field in fields:
            value = want.get(field)
            target = Decimal(value) if value is not None and field in {"debit", "credit", "balance"} else value
            if getattr(got, field) != target:
                return False
    return True


def assert_correct_or_explicit_review(result, expected):
    if result.status == "unsupported_document_type":
        assert result.transactions == []
        assert result.warnings
        return
    if values_match(result.transactions, expected):
        return
    # Every partial, extra, or mis-mapped row must be explicitly flagged;
    # this permits a correct row to remain usable while isolating uncertainty.
    assert result.warnings
    mismatched = []
    for index, row in enumerate(result.transactions):
        if index >= len(expected):
            mismatched.append(index)
            continue
        wanted = [expected[index]]
        if not values_match([row], wanted):
            mismatched.append(index)
    if len(result.transactions) != len(expected):
        mismatched.extend(range(min(len(result.transactions), len(expected)), max(len(result.transactions), len(expected))))
    assert mismatched
    present_mismatches = [index for index in mismatched if index < len(result.transactions)]
    assert all(result.report.rows[index].flagged for index in present_mismatches)
    if len(result.transactions) < len(expected):
        assert result.status != "accepted" or result.report.rows_flagged == len(result.transactions)


@pytest.mark.parametrize("name", [
    "numeric_footers_alternate_continuations",
    "long_final_compact",
    "long_final_large_spacing",
    "headerless_shifted_columns",
    "rotated_table",
    "side_by_side_tables",
])
def test_synthetic_layout_is_correct_or_explicitly_reviewed(name):
    expected = load_expected(name)
    result = extract_bank_statement(FIXTURES / f"{name}.pdf")

    if name in {
        "numeric_footers_alternate_continuations",
        "long_final_compact",
        "long_final_large_spacing",
    }:
        assert result.status == "accepted"
        assert values_match(result.transactions, expected["transactions"])
    elif name == "rotated_table":
        assert result.status == "unsupported_document_type"
        assert result.transactions == []
        assert result.warnings
    else:
        assert_correct_or_explicit_review(result, expected["transactions"])


def test_duplicate_debit_headers_are_flagged_instead_of_assumed_separate_columns():
    expected = load_expected("duplicate_debit_headers")
    result = extract_bank_statement(FIXTURES / "duplicate_debit_headers.pdf")

    assert result.status == "unsupported_document_type" or result.transactions
    if result.transactions:
        assert result.report.rows_flagged == len(result.transactions)
        assert any("ambiguous" in warning.casefold() for warning in result.warnings)
