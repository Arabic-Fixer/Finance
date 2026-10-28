from decimal import Decimal

import pytest

from core.validation import MoneyAmount, validate_balance


CAVEAT = ("does not prove" , "not proof")


def assert_completeness_caveat(result):
    explanation = result.explanation.lower()
    assert any(text in explanation for text in CAVEAT)


def test_matching_balance_pass_includes_completeness_caveat():
    result = validate_balance(opening=Decimal("100.00"), credits=[Decimal("25.00")], debits=[Decimal("10.00")], closing=Decimal("115.00"))
    assert result.passed is True
    assert_completeness_caveat(result)


def test_mismatch_explains_exact_difference():
    result = validate_balance(opening=Decimal("100.00"), credits=[Decimal("25.00")], debits=[Decimal("10.00")], closing=Decimal("114.00"))
    assert result.passed is False
    assert "1.00" in result.explanation
    assert "115.00" in result.explanation and "114.00" in result.explanation


def test_missing_opening_balance_is_not_a_pass():
    result = validate_balance(opening=None, credits=[Decimal("1")], debits=[], closing=Decimal("1"))
    assert result.passed is False
    assert "opening" in result.explanation.lower()


def test_missing_closing_balance_is_not_a_pass():
    result = validate_balance(opening=Decimal("1"), credits=[Decimal("1")], debits=[], closing=None)
    assert result.passed is False
    assert "closing" in result.explanation.lower()


def test_decimal_precision_for_tenth_plus_two_tenths():
    result = validate_balance(opening=Decimal("0.0"), credits=[Decimal("0.1"), Decimal("0.2")], debits=[], closing=Decimal("0.3"))
    assert result.passed is True
    assert_completeness_caveat(result)


def test_multiple_currencies_are_not_added_together():
    result = validate_balance(
        opening=MoneyAmount(Decimal("10.00"), "USD"),
        credits=[MoneyAmount(Decimal("5.00"), "EUR")],
        debits=[],
        closing=MoneyAmount(Decimal("15.00"), "USD"),
    )
    assert result.passed is False
    assert "currency" in result.explanation.lower()


def test_zero_activity_success_also_has_completeness_caveat():
    result = validate_balance(opening=Decimal("8"), credits=[], debits=[], closing=Decimal("8"))
    assert result.passed is True
    assert_completeness_caveat(result)


def test_negative_amounts_are_not_coerced_to_float():
    result = validate_balance(opening=Decimal("1.00"), credits=[Decimal("0.10")], debits=[Decimal("0.20")], closing=Decimal("0.90"))
    assert result.passed is True
    assert isinstance(result.expected_closing, Decimal)
    assert_completeness_caveat(result)
