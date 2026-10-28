"""Balance validation API. Implementation intentionally pending approval."""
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
    expected_closing: Decimal
    reported_closing: Decimal
    difference: Decimal
    explanation: str


def validate_balance(
    *,
    opening: Decimal | MoneyAmount | None,
    credits: Sequence[Decimal | MoneyAmount],
    debits: Sequence[Decimal | MoneyAmount],
    closing: Decimal | MoneyAmount | None,
) -> BalanceValidation:
    raise NotImplementedError
