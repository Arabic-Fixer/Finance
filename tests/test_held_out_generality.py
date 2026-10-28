import json
from decimal import Decimal
from pathlib import Path
import re

import pytest

from core.extraction import extract_bank_statement
from core.normalization import normalize_amount, normalize_date, normalized_match_key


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
    "arabic_rtl",
    "arabic_headers_western",
    "arabic_headers_indic",
    "arabic_mixed_ltr",
    "arabic_rtl_columns",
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


@pytest.mark.parametrize("name", ["scanned_image", "scanned_negligible_text"])
def test_scanned_or_negligible_text_requests_ocr_and_emits_no_rows(name):
    expected = expected_data(name)
    result = extract_bank_statement(FIXTURES / f"{name}.pdf")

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


def test_arabic_match_key_normalizes_diacritics_without_changing_source_text():
    original = "اَلْعَرَبِيَّة"

    assert normalized_match_key(original) == normalized_match_key("العربية")
    assert original == "اَلْعَرَبِيَّة"


def test_eastern_arabic_digits_and_separators_normalize_only_as_numeric_values():
    amount = normalize_amount("−۱٬۱۴۹٫۴۷")
    date = normalize_date("۲۵/۰۳/۲۰۲۶", day_first=True)

    assert amount == Decimal("-1149.47")
    assert date.isoformat() == "2026-03-25"


def test_ambiguous_arabic_text_order_is_preserved_and_flagged():
    expected = expected_data("arabic_uncertain_order")
    result = extract_bank_statement(FIXTURES / "arabic_uncertain_order.pdf")

    assert result.status == expected["status"]
    assert compare_rows(result.transactions, expected["transactions"]) == []
    assert result.report.rows_flagged == 3
    assert result.report.rows_uncertain == 3
    assert all(row.uncertainty_reasons == ("text_order",) for row in result.transactions)


def test_large_image_does_not_reject_text_statement_with_two_final_rows():
    expected = expected_data("large_logo_last_page_two_rows")
    result = extract_bank_statement(FIXTURES / "large_logo_last_page_two_rows.pdf")

    assert result.status == "accepted"
    assert len(result.transactions) == 5
    assert compare_rows(result.transactions, expected["transactions"]) == []
    assert result.balance_check is not None and result.balance_check.passed
    assert result.balance_check.difference == Decimal("0.00")


def test_mixed_text_and_image_pages_return_incomplete_balance_with_page_numbers():
    expected = expected_data("mixed_image_page")
    result = extract_bank_statement(FIXTURES / "mixed_image_page.pdf")

    assert result.status == "incomplete"
    assert len(result.transactions) == expected["rows_expected_from_text_pages"]
    assert result.balance_check is not None
    assert result.balance_check.status == "incomplete"
    assert not result.balance_check.passed
    assert any("page 2" in warning.casefold() for warning in result.warnings)


def test_visual_logical_and_presentation_form_arabic_rows_match_with_digits_intact():
    results = [
        extract_bank_statement(FIXTURES / f"arabic_order_{mode}.pdf")
        for mode in ("visual", "logical", "presentation")
    ]
    expected = expected_data("arabic_order_visual")["transactions"]

    for result in results:
        assert result.status == "accepted"
        assert compare_rows(result.transactions, expected) == []
    descriptions = [[row.description for row in result.transactions] for result in results]
    assert descriptions[0] == descriptions[1] == descriptions[2]
    expected_digits = [re.findall(r"\d+", row["description"]) for row in expected]
    actual_digits = [re.findall(r"\d+", text) for text in descriptions[0]]
    assert actual_digits == expected_digits
