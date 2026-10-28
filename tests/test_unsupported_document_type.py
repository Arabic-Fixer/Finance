import json
from pathlib import Path

import pytest

from core.extraction import extract_bank_statement


FIXTURE_DIR = Path(__file__).parent / "fixtures" / "unsupported"


@pytest.mark.parametrize("name", ["people_payments", "plain_letter", "invoice_lines", "single_entry"])
def test_non_statement_documents_are_rejected_without_partial_rows(name):
    expected = json.loads((FIXTURE_DIR / f"{name}.expected.json").read_text(encoding="utf-8"))

    result = extract_bank_statement(FIXTURE_DIR / f"{name}.pdf")

    assert result.status == expected["status"]
    assert result.transactions == []
    assert result.report.rows_extracted == expected["rows_extracted"]
    assert any(expected["warning_contains"] in warning.casefold() for warning in result.warnings)
    assert result.warnings == ["Unsupported document type: no transaction table detected."]


def test_valid_layout_a_and_layout_b_fixtures_remain_accepted():
    layout_a = extract_bank_statement(Path(__file__).parent / "fixtures" / "layout_a" / "ledger_multi_page.pdf")
    layout_b = extract_bank_statement(Path(__file__).parent / "fixtures" / "layout_b" / "statement_dec_jan.pdf")

    assert layout_a.status == "accepted"
    assert layout_a.report.rows_extracted == 9
    assert layout_b.status == "accepted"
    assert layout_b.report.rows_extracted == 6
