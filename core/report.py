"""Processing report types with independent, potentially overlapping counts."""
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
        return len(self.rows)

    @property
    def rows_flagged(self) -> int:
        return sum(1 for row in self.rows if row.flagged)

    @property
    def rows_uncertain(self) -> int:
        return sum(1 for row in self.rows if row.uncertain)
