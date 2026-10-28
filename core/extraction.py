"""Bank statement extraction API. Implementation intentionally pending approval."""
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path
from typing import Sequence

from core.report import ProcessingReport


@dataclass(frozen=True)
class Transaction:
    date: str
    description: str
    debit: Decimal | None = None
    credit: Decimal | None = None
    amount: Decimal | None = None
    balance: Decimal | None = None


@dataclass(frozen=True)
class ExtractionResult:
    transactions: Sequence[Transaction]
    warnings: Sequence[str]
    opening_balance: Decimal | None
    closing_balance: Decimal | None
    report: ProcessingReport


def extract_bank_statement(pdf_path: str | Path) -> ExtractionResult:
    raise NotImplementedError
