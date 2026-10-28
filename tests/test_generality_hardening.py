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
    "unrecognized_numeric_footer",
    "final_row_disclaimer",
    "detached_final_text",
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
        "unrecognized_numeric_footer",
    }:
        assert result.status == "accepted"
        assert values_match(result.transactions, expected["transactions"])
        if name in {"long_final_compact", "long_final_large_spacing"}:
            assert result.report.rows[-1].flagged
            assert not result.report.rows[-1].uncertain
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


def test_unrecognized_numeric_footer_is_withheld_and_uncertain():
    result = extract_bank_statement(FIXTURES / "unrecognized_numeric_footer.pdf")
    row = result.transactions[0]

    assert row.debit is None
    assert row.credit == Decimal("125.00")
    assert ("debit", "17") in row.raw_amounts
    assert result.report.rows[0].flagged
    assert result.report.rows[0].uncertain
    assert "unanchored_numeric_cell" in row.uncertainty_reasons
    assert result.balance_check is not None
    assert result.balance_check.rows_affecting == 1


def test_trailing_final_row_text_is_visible_and_flagged():
    expected = load_expected("final_row_disclaimer")
    result = extract_bank_statement(FIXTURES / "final_row_disclaimer.pdf")
    row = result.transactions[-1]

    assert len(row.description) > len(expected["transactions"][-1]["description"])
    assert result.report.rows[-1].flagged
    assert not result.report.rows[-1].uncertain
    assert "trailing_text" in row.uncertainty_reasons


def test_detached_final_text_is_excluded_and_counted_without_cell_content():
    expected = load_expected("detached_final_text")
    result = extract_bank_statement(FIXTURES / "detached_final_text.pdf")

    assert result.status == "accepted"
    assert values_match(result.transactions, expected["transactions"])
    assert not result.report.rows[-1].flagged
    assert any("unattached_text_lines:1" in warning for warning in result.warnings)
