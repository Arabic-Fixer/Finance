"""Value-preserving normalization API. Implementation intentionally pending approval."""
from dataclasses import dataclass
from datetime import date
from decimal import Decimal


@dataclass(frozen=True)
class NormalizedAmount:
    value: Decimal | None
    uncertain: bool
    warning: str | None = None


def normalize_amount(source: str) -> NormalizedAmount:
    raise NotImplementedError


def normalize_date(source: str) -> date:
    raise NotImplementedError
