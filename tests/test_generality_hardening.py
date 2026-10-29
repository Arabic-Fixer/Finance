"""Synthetic regressions for extraction layouts that can silently fail."""

import json
import pickle
from dataclasses import asdict
from decimal import Decimal
from pathlib import Path

import pytest

from core.extraction import Transaction, extract_bank_statement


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
            assert " ".join(filter(None, (result.transactions[-1].description, result.transactions[-1].trailing_text))) == " ".join(
                filter(None, (expected["transactions"][-1]["description"], expected["transactions"][-1].get("trailing_text")))
            )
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

    # Previously: assert len(row.description) > len(expected["transactions"][-1]["description"])
    # The approved trailing-text contract keeps below-row text in its own field.
    assert " ".join(filter(None, (row.description, row.trailing_text))) == " ".join(
        filter(None, (expected["transactions"][-1]["description"], expected["transactions"][-1].get("trailing_text")))
    )
    assert len(result.transactions) == len(expected["transactions"])
    assert result.report.rows[-1].flagged
    assert not result.report.rows[-1].uncertain
    assert "trailing_text" in row.flagged_reasons


def test_detached_final_text_is_retained_and_counted_without_cell_content(caplog):
    expected = load_expected("detached_final_text")
    result = extract_bank_statement(FIXTURES / "detached_final_text.pdf")

    assert result.status == "accepted"
    assert values_match(result.transactions, expected["transactions"])
    # Previously: assert not result.report.rows[-1].flagged
    # Below-row text is now retained and flagged under the approved contract.
    assert result.report.rows[-1].flagged
    assert "trailing_text" in result.transactions[-1].flagged_reasons
    assert not result.report.rows[-1].uncertain
    # Previously: assert any("unattached_text_lines:1" in warning for warning in result.warnings)
    assert any("trailing_text_lines:1" in warning for warning in result.warnings)
    assert result.transactions[-1].trailing_text
    assert expected["transactions"][-1]["trailing_text"] not in " ".join(result.warnings)
    assert expected["transactions"][-1]["trailing_text"] not in caplog.text


@pytest.mark.parametrize("name", ["indented_continuation_12pt", "detached_footer_42pt"])
def test_indented_and_far_final_lines_are_retained_separately(name):
    expected = load_expected(name)
    result = extract_bank_statement(FIXTURES / f"{name}.pdf")
    row = result.transactions[-1]

    assert len(result.transactions) == len(expected["transactions"])
    assert values_match(result.transactions, expected["transactions"])
    assert row.trailing_text
    assert row.flagged_reasons == ("trailing_text",)
    assert result.report.rows[-1].flagged
    assert not result.report.rows[-1].uncertain


@pytest.mark.parametrize(
    ("name", "flagged_index"),
    [("nonfinal_page_trailing_text", 1)],
)
def test_unrecognized_text_below_nonfinal_page_last_row_is_flagged(name, flagged_index):
    expected = load_expected(name)
    result = extract_bank_statement(FIXTURES / f"{name}.pdf")

    assert len(result.transactions) == len(expected["transactions"])
    assert result.report.rows[flagged_index].flagged
    assert result.report.rows[flagged_index].uncertain is False
    assert result.transactions[flagged_index].trailing_text
    assert result.transactions[flagged_index].flagged_reasons == ("trailing_text",)
    assert sum(row.flagged for row in result.report.rows) == 1


def test_repeated_disclaimer_below_each_pages_last_row_is_excluded():
    expected = load_expected("repeated_page_disclaimer")
    result = extract_bank_statement(FIXTURES / "repeated_page_disclaimer.pdf")

    assert len(result.transactions) == len(expected["transactions"])
    assert values_match(result.transactions, expected["transactions"])
    assert result.report.rows_flagged == 0
    assert not any(warning.startswith("trailing_text_lines:") for warning in result.warnings)


def test_trailing_text_is_hidden_from_repr_and_generic_serialization():
    marker = "synthetic trailing marker"
    row = Transaction(date="2026-01-01", description="synthetic description", trailing_text=marker)

    assert marker not in repr(row)
    assert marker not in repr(asdict(row))
    with pytest.raises(TypeError, match="cannot be serialized generically"):
        pickle.dumps(row)
