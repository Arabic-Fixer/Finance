"""Processing report types. Implementation intentionally pending approval."""
from dataclasses import dataclass
from typing import Sequence


@dataclass(frozen=True)
class ReportRow:
    flagged: bool = False
    uncertain: bool = False


@dataclass(frozen=True)
class ProcessingReport:
    rows: Sequence[ReportRow]

    @property
    def rows_extracted(self) -> int:
        raise NotImplementedError

    @property
    def rows_flagged(self) -> int:
        raise NotImplementedError

    @property
    def rows_uncertain(self) -> int:
        raise NotImplementedError
