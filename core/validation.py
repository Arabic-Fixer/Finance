"""Currency-aware balance checks using Decimal arithmetic only."""
from dataclasses import dataclass
from decimal import Decimal
from typing import Sequence


@dataclass(frozen=True)
class MoneyAmount:
    amount: Decimal
    currency: str


@dataclass(frozen=True)
class BalanceValidation:
    passed: bool
    expected_closing: Decimal | None
    reported_closing: Decimal | None
    difference: Decimal | None
    explanation: str
    rows_affecting: int = 0
    status: str = "complete"


def validate_balance(
    *,
    opening: Decimal | MoneyAmount | None,
    credits: Sequence[Decimal | MoneyAmount],
    debits: Sequence[Decimal | MoneyAmount],
    closing: Decimal | MoneyAmount | None,
) -> BalanceValidation:
    entries = [opening, *credits, *debits, closing]
    for entry in entries:
        if entry is not None and not isinstance(entry, (Decimal, MoneyAmount)):
            raise TypeError("Money values must be Decimal or MoneyAmount; float is not accepted.")
        if isinstance(entry, MoneyAmount) and not isinstance(entry.amount, Decimal):
            raise TypeError("MoneyAmount.amount must be Decimal.")

    if opening is None:
        return BalanceValidation(False, None, _decimal_value(closing), None, "Cannot validate balance: opening balance is missing.")
    if closing is None:
        return BalanceValidation(False, None, None, None, "Cannot validate balance: closing balance is missing.")

    currencies = {
        entry.currency
        for entry in entries
        if isinstance(entry, MoneyAmount)
    }
    has_unlabelled_values = any(isinstance(entry, Decimal) for entry in entries if entry is not None)
    if len(currencies) > 1:
        return BalanceValidation(
            False, None, _decimal_value(closing), None,
            "Cannot validate balance across multiple currencies: convert or validate each currency separately.",
        )
    if currencies and has_unlabelled_values:
        return BalanceValidation(
            False, None, _decimal_value(closing), None,
            "Cannot validate balance: currency is missing from one or more monetary values.",
        )

    opening_value = _decimal_value(opening)
    closing_value = _decimal_value(closing)
    credits_total = sum((_decimal_value(value) for value in credits), Decimal("0"))
    debits_total = sum((_decimal_value(value) for value in debits), Decimal("0"))
    expected = opening_value + credits_total - debits_total
    difference = closing_value - expected
    if difference == 0:
        currency_note = f" ({next(iter(currencies))})" if currencies else ""
        explanation = (
            f"Balance check passed{currency_note}: opening balance + credits - debits equals "
            f"the reported closing balance ({expected}). A pass does not prove that every transaction was extracted correctly."
        )
        return BalanceValidation(True, expected, closing_value, difference, explanation)

    currency_note = f" {next(iter(currencies))}" if currencies else ""
    explanation = (
        f"Balance check failed{currency_note}: expected closing balance {expected}, but reported closing balance "
        f"{closing_value}; exact difference (reported minus expected) is {difference}."
    )
    return BalanceValidation(False, expected, closing_value, difference, explanation)


def _decimal_value(value: Decimal | MoneyAmount | None) -> Decimal | None:
    if value is None:
        return None
    if isinstance(value, MoneyAmount):
        return value.amount
    return value
