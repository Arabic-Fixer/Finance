import json
from decimal import Decimal
from pathlib import Path

import pytest

from core.extraction import extract_bank_statement


FIXTURES = Path(__file__).parent / "fixtures" / "held_out"


def expected_data(name):
    return json.loads((FIXTURES / f"{name}.expected.json").read_text(encoding="utf-8"))


def compare_rows(actual_rows, expected_rows):
    mismatches = []
    for index, expected in enumerate(expected_rows):
        if index >= len(actual_rows):
            mismatches.append(index)
            continue
        actual = actual_rows[index]
        for field in ("date", "description", "debit", "credit", "amount", "balance"):
            if field not in expected:
                continue
            value = expected[field]
            if value == "":
                value = None
            target = Decimal(value) if value is not None and field in {"debit", "credit", "amount", "balance"} else value
            if getattr(actual, field) != target:
                mismatches.append(index)
                break
    if len(actual_rows) != len(expected_rows):
        mismatches.extend(range(min(len(actual_rows), len(expected_rows)), max(len(actual_rows), len(expected_rows))))
    return sorted(set(mismatches))


@pytest.mark.parametrize("name", [
    "separate_columns",
    "separate_columns_headerless_page2",
    "iso_dot_decimal",
    "dotted_two_digit_year",
    pytest.param("arabic_rtl", marks=pytest.mark.xfail(strict=True, reason="Arabic table headers are not recognized by the current parser")),
    "parentheses_negative",
    "no_balances",
])
def test_held_out_statement_matches_expected(name):
    expected = expected_data(name)
    result = extract_bank_statement(FIXTURES / f"{name}.pdf")

    assert result.status == expected["status"]
    assert len(result.transactions) == len(expected["transactions"])
    assert compare_rows(result.transactions, expected["transactions"]) == []
    if expected.get("balance_difference") == "not_checkable":
        assert result.balance_check is None
    else:
        assert result.balance_check is not None
        assert result.balance_check.difference == Decimal(expected["balance_difference"])


@pytest.mark.xfail(strict=True, reason="Scanned PDFs are rejected but the result status does not yet say needs_ocr")
def test_scanned_image_requests_ocr_and_emits_no_rows():
    expected = expected_data("scanned_image")
    result = extract_bank_statement(FIXTURES / "scanned_image.pdf")

    assert result.status == expected["status"]
    assert result.transactions == []
    assert any(expected["warning_contains"].casefold() in warning.casefold() for warning in result.warnings)


def test_headerless_statement_never_emits_silently_guessed_rows():
    expected = expected_data("headerless_valid")
    result = extract_bank_statement(FIXTURES / "headerless_valid.pdf")

    assert result.status in expected["allowed_statuses"]
    if result.status == "accepted_with_inferred_map":
        assert result.report.rows_extracted == len(expected["transactions"])
        assert result.report.rows_flagged == len(expected["transactions"])
        assert any("column_map_inferred" in warning for warning in result.warnings)
    else:
        assert result.status == "unsupported_document_type"
        assert result.transactions == []
        assert result.warnings


def test_no_opening_or_closing_balance_is_not_a_balance_failure_or_pass():
    result = extract_bank_statement(FIXTURES / "no_balances.pdf")

    assert result.status == "accepted"
    assert len(result.transactions) == 3
    assert result.balance_check is None
