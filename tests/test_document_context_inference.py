from decimal import Decimal

from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas

from core.extraction import extract_bank_statement


COLUMNS = [
    ("A/N", 25), ("Date", 80), ("Reason", 150), ("Branch", 340),
    ("Valeur", 390), ("Transaction Number", 450), ("Amount (EUR)", 550),
]


def make_statement(path, dates, amounts, closing="100.00"):
    pdf = canvas.Canvas(str(path), pagesize=A4)
    _width, height = A4
    y = height - 45
    pdf.drawString(28, y, "Previous gross balance EUR 100,00 Π")
    y -= 25
    for label, x in COLUMNS:
        pdf.setFont("Helvetica", 6)
        pdf.drawString(x, y, label)
    y -= 22
    for index, (date, amount) in enumerate(zip(dates, amounts), 1):
        cells = [str(index), date, f"Synthetic row {index}", "1", date, f"SYN{index:03d}", amount]
        for (_label, x), value in zip(COLUMNS, cells):
            pdf.drawString(x, y, value)
        y -= 24
    pdf.drawString(28, y - 5, f"New gross balance EUR {closing} Π")
    pdf.save()


def test_document_day_greater_than_twelve_proves_day_first(tmp_path):
    path = tmp_path / "date_proven.pdf"
    make_statement(path, ["23/10/2026", "2/10/2026", "1/10/2026"], ["1,00 C", "1,00 D", "0,00 C"])

    result = extract_bank_statement(path)

    assert result.report.rows_uncertain == 0
    assert [row.date for row in result.transactions] == ["2026-10-23", "2026-10-02", "2026-10-01"]


def test_all_ambiguous_document_dates_are_flagged_but_balance_still_runs(tmp_path):
    path = tmp_path / "dates_ambiguous.pdf"
    make_statement(path, ["2/3/2026", "3/4/2026", "4/5/2026"], ["2,00 C", "1,00 D", "0,00 C"], closing="101,00")

    result = extract_bank_statement(path)

    assert result.report.rows_uncertain == 3
    assert result.balance_check is not None
    assert result.balance_check.difference == Decimal("0.00")


def test_document_locale_proof_flags_only_unparseable_amount(tmp_path):
    path = tmp_path / "amount_locale.pdf"
    make_statement(path, ["23/10/2026", "22/10/2026", "21/10/2026"], ["1,00 C", "1.14 D", "1,00 D"])

    result = extract_bank_statement(path)

    assert result.report.rows_uncertain == 1
    assert result.report.rows_flagged == 1
    assert result.transactions[0].amount == Decimal("1.00")
    assert result.transactions[1].amount is None
    assert result.transactions[2].amount == Decimal("-1.00")


def test_date_only_uncertainty_does_not_hide_exact_balance_difference(tmp_path):
    path = tmp_path / "date_only_uncertain.pdf"
    make_statement(path, ["2/3/2026", "3/4/2026", "4/5/2026"], ["2,00 C", "1,00 D", "0,00 C"], closing="100,50")

    result = extract_bank_statement(path)

    assert result.report.rows_uncertain == 3
    assert result.balance_check is not None
    assert result.balance_check.difference == Decimal("-0.50")


def test_locale_proof_is_not_carried_between_documents(tmp_path):
    first = tmp_path / "first_document.pdf"
    second = tmp_path / "second_document.pdf"
    make_statement(first, ["23/10/2026", "22/10/2026", "21/10/2026"], ["1,00 C", "1,00 D", "0,00 C"])
    make_statement(second, ["23/10/2026", "22/10/2026", "21/10/2026"], ["1.149 D", "2 C", "0 C"])

    first_result = extract_bank_statement(first)
    second_result = extract_bank_statement(second)

    assert first_result.report.rows_uncertain == 0
    assert second_result.report.rows_uncertain == 1
    assert second_result.transactions[0].amount is None
