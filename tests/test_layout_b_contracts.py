import json
from decimal import Decimal
from pathlib import Path

from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas

import core.extraction as extraction
from core.extraction import extract_bank_statement


FIXTURE_DIR = Path(__file__).parent / "fixtures" / "layout_b"
PDF_PATH = FIXTURE_DIR / "statement_dec_jan.pdf"
EXPECTED = json.loads((FIXTURE_DIR / "statement_dec_jan.expected.json").read_text(encoding="utf-8"))
ROLLOVER_DIR = Path(__file__).parent / "fixtures" / "layout_b_year_rollover"


def test_layout_b_maps_columns_and_resolves_dates_from_statement_period():
    result = extract_bank_statement(PDF_PATH)

    assert len(result.transactions) == 6
    assert [row.date for row in result.transactions] == [row["date"] for row in EXPECTED["transactions"]]
    assert [row.value_date for row in result.transactions] == [row["value_date"] for row in EXPECTED["transactions"]]
    assert all("year_uncertain" not in row.uncertainty_reasons for row in result.transactions)
    assert result.transactions[0].branch == "014"
    assert result.transactions[1].branch is None


def test_wrapped_description_is_joined_and_ambiguous_row_is_retained():
    result = extract_bank_statement(PDF_PATH)

    assert result.transactions[1].description == "Synthetic wrapped service charge continued reference"
    assert result.transactions[2].amount is None
    assert result.report.rows_flagged == 1
    assert result.report.rows_uncertain == 1
    assert result.transactions[2].uncertainty_reasons == ("amount_locale",)


def test_forward_line_pair_is_checked_but_not_extracted_as_transactions():
    result = extract_bank_statement(PDF_PATH)

    assert len(result.transactions) == 6
    assert result.forward_line_check.pairs_checked == 1
    assert result.forward_line_check.mismatches == 0
    assert result.forward_line_check.passed


def test_layout_b_balance_uses_signed_amounts_and_reports_exact_difference():
    result = extract_bank_statement(PDF_PATH)

    assert result.balance_check is not None
    assert result.balance_check.difference == Decimal("0.00")
    assert result.balance_check.rows_affecting == 1
    assert not result.balance_check.passed
    assert result.transactions[0].debit == Decimal("10.00")
    assert result.transactions[3].debit == Decimal("3.00")
    assert result.transactions[4].credit == Decimal("5.00")


def test_missing_period_marks_year_uncertain_but_keeps_balance_check(tmp_path):
    path = tmp_path / "period_missing.pdf"
    pdf = canvas.Canvas(str(path), pagesize=A4)
    _width, height = A4
    y = height - 50
    pdf.drawString(28, y, "Previous Balance EUR 100,00")
    y -= 24
    for label, x in [("Date", 28), ("Transaction", 100), ("Debit/Credit", 405), ("Value Date", 500)]:
        pdf.setFont("Helvetica", 8)
        pdf.drawString(x, y, label)
    y -= 24
    rows = [("02/01", "Synthetic row one", "-1,00"), ("03/01", "Synthetic row two", "0,00"), ("04/01", "Synthetic row three", "0,00")]
    for row_index, (date_text, description, amount) in enumerate(rows):
        row_y = y - row_index * 22
        for text, x in [(date_text, 28), (description, 100), (amount, 405), (date_text, 500)]:
            pdf.setFont("Helvetica", 8)
            pdf.drawString(x, row_y, text)
    pdf.drawString(28, y - 70, "New Balance EUR 99,00")
    pdf.save()

    result = extract_bank_statement(path)

    assert result.transactions[0].uncertainty_reasons == ("year_uncertain",)
    assert result.balance_check is not None
    assert result.balance_check.difference == Decimal("0.00")


def test_mismatched_forward_values_are_warned(monkeypatch):
    original = extraction._parse_balance

    def mismatched_brought_value(text, warnings, label):
        if label == "brought-forward balance":
            return Decimal("109.00")
        return original(text, warnings, label)

    monkeypatch.setattr(extraction, "_parse_balance", mismatched_brought_value)
    result = extract_bank_statement(PDF_PATH)

    assert result.forward_line_check.pairs_checked == 1
    assert result.forward_line_check.mismatches == 1
    assert not result.forward_line_check.passed
    assert any("carried-forward" in warning.casefold() for warning in result.warnings)


def test_yearless_dates_resolve_across_december_january_boundary_and_forward_rows_are_excluded():
    expected = json.loads((ROLLOVER_DIR / "dec_jan_year_resolution.expected.json").read_text(encoding="utf-8"))
    result = extract_bank_statement(ROLLOVER_DIR / "dec_jan_year_resolution.pdf")

    assert [row.date for row in result.transactions] == [row["date"] for row in expected["transactions"]]
    assert [row.value_date for row in result.transactions] == [row["value_date"] for row in expected["transactions"]]
    assert all("year_uncertain" not in row.uncertainty_reasons for row in result.transactions)
    assert len(result.transactions) == len(expected["transactions"]) == 4
    assert all("forward" not in row.description.casefold() for row in result.transactions)
    assert result.forward_line_check is not None
    assert result.forward_line_check.pairs_checked == 1
    assert result.forward_line_check.mismatches == 0
    assert result.forward_line_check.passed


def test_date_outside_statement_period_preserves_yearless_value_and_flags_uncertainty():
    expected = json.loads((ROLLOVER_DIR / "year_unresolved_outside_period.expected.json").read_text(encoding="utf-8"))
    result = extract_bank_statement(ROLLOVER_DIR / "year_unresolved_outside_period.pdf")

    row = result.transactions[0]
    assert row.date == expected["transactions"][0]["date"]
    assert row.value_date == expected["transactions"][0]["value_date"]
    assert row.uncertainty_reasons == ("year_uncertain",)
    assert result.report.rows_flagged == 1
    assert result.report.rows_uncertain == 1


def test_uncertain_running_balance_is_flagged_and_retained_as_source_text(tmp_path):
    path = tmp_path / "synthetic_uncertain_running_balance.pdf"
    pdf = canvas.Canvas(str(path), pagesize=A4)
    _width, height = A4
    y = height - 45
    pdf.drawString(28, y, "Statement Period: 01/01/2026 - 05/01/2026")
    y -= 20
    pdf.drawString(28, y, "Previous Balance EUR 10,00")
    y -= 24
    for label, x in [("Date", 28), ("Transaction", 120), ("Debit/Credit", 405), ("Balance", 500)]:
        pdf.drawString(x, y, label)
    y -= 22
    rows = [("02/01", "Synthetic row one", "-1,00", "9,0"), ("03/01", "Synthetic row two", "1,00", "10,00"), ("04/01", "Synthetic row three", "0,00", "10,00")]
    for index, row in enumerate(rows):
        for value, x in zip(row, [28, 120, 405, 500]):
            pdf.drawString(x, y - index * 22, value)
    pdf.drawString(28, y - 78, "New Balance EUR 10,00")
    pdf.save()

    result = extract_bank_statement(path)

    assert result.transactions[0].balance is None
    assert ("balance", "9,0") in result.transactions[0].raw_amounts
    assert "amount_locale" in result.transactions[0].uncertainty_reasons
    assert result.report.rows_flagged == 1
    assert result.report.rows_uncertain == 1
