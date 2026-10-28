"""Generate a synthetic multi-page Layout A ledger fixture."""
from __future__ import annotations

import json
from pathlib import Path
from reportlab.lib.pagesizes import A4
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas

ROOT = Path(__file__).parent / "fixtures" / "layout_a"
FONT_PATH = Path("/System/Library/Fonts/Supplemental/Arial Unicode.ttf")
COLUMNS = [
    ("A/N", 28, "source_index"),
    ("Date", 66, "date_source"),
    ("Reason", 130, "reason"),
    ("Branch", 348, "branch"),
    ("Valeur", 395, "value_date_source"),
    ("Transaction Number", 445, "transaction_number"),
    ("Amount (EUR)", 535, "amount_source"),
]

ROWS = [
    {"source_index": "1", "date_source": "23/10/2026", "date": "2026-10-23", "reason": "Synthetic payment", "branch": "31", "value_date_source": "23/10/2026", "transaction_number": "TX90001", "amount_source": "100,00 D", "amount": "-100.00", "direction": "D"},
    {"source_index": "2", "date_source": "22/10/2026", "date": "2026-10-22", "reason": "Synthetic receipt", "branch": "31", "value_date_source": "22/10/2026", "transaction_number": "TX90002", "amount_source": "200,00 C", "amount": "200.00", "direction": "C"},
    {"source_index": "3", "date_source": "21/10/2026", "date": "2026-10-21", "reason": "Repeated synthetic charge", "branch": "42", "value_date_source": "21/10/2026", "transaction_number": "TX90003", "amount_source": "12,34 D", "amount": "-12.34", "direction": "D"},
    {"source_index": "4", "date_source": "21/10/2026", "date": "2026-10-21", "reason": "Repeated synthetic charge", "branch": "42", "value_date_source": "21/10/2026", "transaction_number": "TX90003", "amount_source": "12,34 D", "amount": "-12.34", "direction": "D"},
    {"source_index": "5", "date_source": "20/10/2026", "date": "2026-10-20", "reason": "Ambiguous synthetic amount", "branch": "42", "value_date_source": "20/10/2026", "transaction_number": "TX90005", "amount_source": "1.149 D", "amount": None, "truth_amount": "-1149.00", "direction": "D", "uncertain": True},
    {"source_index": "6", "date_source": "19/10/2026", "date": "2026-10-19", "reason": "Synthetic service charge with a long reference number 123456", "branch": "42", "value_date_source": "19/10/2026", "transaction_number": "TX90006", "amount_source": "5,67 D", "amount": "-5.67", "direction": "D", "wrapped": True},
    {"source_index": "7", "date_source": "18/10/2026", "date": "2026-10-18", "reason": "Synthetic \u0391-key / A-key", "branch": "42", "value_date_source": "18/10/2026", "transaction_number": "TX90007", "amount_source": "10,00 C", "amount": "10.00", "direction": "C"},
    {"source_index": "9", "date_source": "17/10/2026", "date": "2026-10-17", "reason": "Synthetic debit after gap", "branch": "42", "value_date_source": "17/10/2026", "transaction_number": "TX90009", "amount_source": "7,00 D", "amount": "-7.00", "direction": "D"},
    {"source_index": "10", "date_source": "16/10/2026", "date": "2026-10-16", "reason": "Synthetic credit after gap", "branch": "42", "value_date_source": "16/10/2026", "transaction_number": "TX90010", "amount_source": "25,00 C", "amount": "25.00", "direction": "C"},
]
PREVIOUS_BALANCE = "1000,00"
NEW_BALANCE = "948,65"


def draw_cell(pdf, x: float, y: float, value: str, font: str, size: int = 8) -> None:
    pdf.setFont(font, size)
    pdf.drawString(x, y, value)


def draw_header(pdf, y: float, font: str) -> None:
    for label, x, _field in COLUMNS:
        draw_cell(pdf, x, y, label, font, 7)


def main() -> None:
    if not FONT_PATH.exists():
        raise RuntimeError("A Unicode-capable font is required for the synthetic fixture.")
    ROOT.mkdir(parents=True, exist_ok=True)
    pdfmetrics.registerFont(TTFont("SyntheticUnicode", str(FONT_PATH)))
    pdf = canvas.Canvas(str(ROOT / "ledger_multi_page.pdf"), pagesize=A4)
    page_width, page_height = A4
    pages = [ROWS[0:3], ROWS[3:6], ROWS[6:9]]
    for page_index, page_rows in enumerate(pages):
        y = page_height - 48
        if page_index == 0:
            draw_cell(pdf, 28, y, f"Previous gross balance EUR {PREVIOUS_BALANCE} \u03a0", "SyntheticUnicode", 9)
            y -= 27
            draw_header(pdf, y, "SyntheticUnicode")
            y -= 21
        for row in page_rows:
            for _label, x, field in COLUMNS:
                value = row.get(field, "")
                if row.get("wrapped") and field == "reason":
                    draw_cell(pdf, x, y, "Synthetic service charge with a long", "SyntheticUnicode")
                    draw_cell(pdf, x + 7, y - 10, "reference number 123456", "SyntheticUnicode", 7)
                else:
                    draw_cell(pdf, x, y, value, "SyntheticUnicode")
            y -= 25
        if page_index == len(pages) - 1:
            y -= 6
            draw_cell(pdf, 28, y, f"New gross balance EUR {NEW_BALANCE} \u03a0", "SyntheticUnicode", 9)
        draw_cell(pdf, 28, 24, "Synthetic business footer | synthetic user | synthetic date", "SyntheticUnicode", 7)
        if page_index < len(pages) - 1:
            pdf.showPage()
    pdf.save()

    expected = {
        "layout": "A",
        "columns": ["A/N", "Date", "Reason", "Branch", "Valeur", "Transaction Number", "Amount (EUR)"],
        "previous_gross_balance": "1000.00",
        "new_gross_balance": "948.65",
        "transactions": ROWS,
        "sequence_gaps": ["8"],
        "ambiguous_source_index": "5",
        "duplicate_looking_source_indexes": ["3", "4"],
        "greek_latin_confusable_source_index": "7",
    }
    (ROOT / "ledger_multi_page.expected.json").write_text(
        json.dumps(expected, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )


if __name__ == "__main__":
    main()
