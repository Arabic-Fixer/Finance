"""Generate invented Layout B year-resolution regression fixtures."""
from __future__ import annotations

import json
from pathlib import Path

from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas


OUT = Path(__file__).parent / "fixtures" / "layout_b_year_rollover"
HEADERS = [("Date", 28), ("Transaction", 125), ("Debit/Credit", 405), ("Value Date", 500)]


def draw_header(pdf, y):
    pdf.setFont("Helvetica", 8)
    for label, x in HEADERS:
        pdf.drawString(x, y, label)


def draw_rows(pdf, y, rows):
    for offset, (day, label, amount) in enumerate(rows):
        row_y = y - offset * 22
        for text, x in [(day, 28), (label, 125), (amount, 405), (day, 500)]:
            pdf.setFont("Helvetica", 8)
            pdf.drawString(x, row_y, text)


def write_statement(name, period, pages, opening, closing, carried, brought):
    pdf_path = OUT / f"{name}.pdf"
    pdf = canvas.Canvas(str(pdf_path), pagesize=A4)
    _width, height = A4
    for page_no, rows in enumerate(pages):
        y = height - 45
        if page_no == 0:
            if period:
                pdf.drawString(28, y, period)
                y -= 22
            pdf.drawString(28, y, f"Previous Balance EUR {opening}")
            y -= 24
        else:
            pdf.drawString(28, y, f"Balance Brought Forward EUR {brought}")
            y -= 24
        draw_header(pdf, y)
        draw_rows(pdf, y - 22, rows)
        if page_no < len(pages) - 1:
            pdf.drawString(28, 40, f"Balance Carried Forward EUR {carried}")
        else:
            pdf.drawString(28, 40, f"New Balance EUR {closing}")
        if page_no < len(pages) - 1:
            pdf.showPage()
    pdf.save()


def write_expected(name, period, opening, closing, forward_pairs, transactions):
    payload = {
        "layout": "B",
        "statement_period": period,
        "opening_balance": opening,
        "closing_balance": closing,
        "forward_pairs": forward_pairs,
        "transactions": transactions,
    }
    (OUT / f"{name}.expected.json").write_text(
        json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )


def main():
    OUT.mkdir(parents=True, exist_ok=True)

    # A two-page Dec-to-Jan period: yearless dates resolve on opposite sides
    # of the year boundary. Forward lines must remain outside the row set.
    resolved_name = "dec_jan_year_resolution"
    resolved_rows = [
        {"date_source": "30/12", "date": "2025-12-30", "value_date_source": "30/12", "value_date": "2025-12-30", "description": "Invented December debit", "amount_source": "-5,00", "amount": "-5.00"},
        {"date_source": "31/12", "date": "2025-12-31", "value_date_source": "31/12", "value_date": "2025-12-31", "description": "Invented December credit", "amount_source": "2,00", "amount": "2.00"},
        {"date_source": "01/01", "date": "2026-01-01", "value_date_source": "01/01", "value_date": "2026-01-01", "description": "Invented January debit", "amount_source": "-1,00", "amount": "-1.00"},
        {"date_source": "03/01", "date": "2026-01-03", "value_date_source": "03/01", "value_date": "2026-01-03", "description": "Invented January credit", "amount_source": "4,00", "amount": "4.00"},
    ]
    write_statement(
        resolved_name,
        "Statement Period: 20/12/2025 - 10/01/2026",
        [[("30/12", "Invented December debit", "-5,00"), ("31/12", "Invented December credit", "2,00")], [("01/01", "Invented January debit", "-1,00"), ("03/01", "Invented January credit", "4,00")]],
        "100,00", "100,00", "97,00", "97,00",
    )
    write_expected(resolved_name, {"start": "2025-12-20", "end": "2026-01-10"}, "100.00", "100.00", [{"carried": "97.00", "brought": "97.00", "matches": True}], resolved_rows)

    # The printed period does not include the Dec transaction date, so its
    # year cannot be resolved and the original date value must be preserved.
    unresolved_name = "year_unresolved_outside_period"
    unresolved_rows = [
        {"date_source": "02/01", "date": "02/01", "value_date_source": "02/01", "value_date": "02/01", "description": "Invented unresolved date", "amount_source": "-1,00", "amount": "-1.00", "uncertain": True},
        {"date_source": "10/01", "date": "2026-01-10", "value_date_source": "10/01", "value_date": "2026-01-10", "description": "Invented in-period date", "amount_source": "1,00", "amount": "1.00"},
        {"date_source": "12/01", "date": "2026-01-12", "value_date_source": "12/01", "value_date": "2026-01-12", "description": "Invented second in-period date", "amount_source": "0,00", "amount": "0.00"},
    ]
    write_statement(
        unresolved_name,
        "Statement Period: 05/01/2026 - 20/01/2026",
        [[("02/01", "Invented unresolved date", "-1,00"), ("10/01", "Invented in-period date", "1,00"), ("12/01", "Invented second in-period date", "0,00")]],
        "50,00", "50,00", "50,00", "50,00",
    )
    write_expected(unresolved_name, {"start": "2026-01-05", "end": "2026-01-20"}, "50.00", "50.00", [], unresolved_rows)


if __name__ == "__main__":
    main()
