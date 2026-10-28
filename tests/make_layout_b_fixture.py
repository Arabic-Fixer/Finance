"""Generate a synthetic multi-page signed-amount statement fixture."""
from __future__ import annotations

import json
from pathlib import Path

from reportlab.lib.pagesizes import A4
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas


ROOT = Path(__file__).parent / "fixtures" / "layout_b"
FONT_PATH = Path("/System/Library/Fonts/Supplemental/Arial Unicode.ttf")
PERIOD = "Statement Period: 15/12/2025 - 15/01/2026"
ROWS = [
    {"date_source": "29/12", "date": "2025-12-29", "description": "Synthetic opening week payment", "branch": "014", "amount_source": "-10,00", "amount": "-10.00", "value_date_source": "29/12", "value_date": "2025-12-29"},
    {"date_source": "30/12", "date": "2025-12-30", "description": "Synthetic wrapped service charge continued reference", "branch": None, "amount_source": "20,00", "amount": "20.00", "value_date_source": "30/12", "value_date": "2025-12-30", "wrapped": True},
    {"date_source": "31/12", "date": "2025-12-31", "description": "Synthetic ambiguous amount row", "branch": "021", "amount_source": "1.14", "amount": None, "value_date_source": "31/12", "value_date": "2025-12-31", "uncertain": True},
    {"date_source": "02/01", "date": "2026-01-02", "description": "Synthetic January debit", "branch": None, "amount_source": "-3,00", "amount": "-3.00", "value_date_source": "02/01", "value_date": "2026-01-02"},
    {"date_source": "03/01", "date": "2026-01-03", "description": "Synthetic January credit", "branch": "021", "amount_source": "5,00", "amount": "5.00", "value_date_source": "03/01", "value_date": "2026-01-03"},
    {"date_source": "05/01", "date": "2026-01-05", "description": "Synthetic final debit", "branch": "014", "amount_source": "-2,00", "amount": "-2.00", "value_date_source": "05/01", "value_date": "2026-01-05"},
]
COLUMNS = [("Date", 28), ("Transaction", 100), ("Branch", 350), ("Debit/Credit", 405), ("Value Date", 500)]


def draw_header(pdf, y):
    pdf.setFont("Helvetica", 8)
    for label, x in COLUMNS:
        pdf.drawString(x, y, label)


def main():
    if not FONT_PATH.exists():
        raise RuntimeError("A Unicode-capable font is required for the synthetic fixture.")
    ROOT.mkdir(parents=True, exist_ok=True)
    pdfmetrics.registerFont(TTFont("SyntheticUnicodeB", str(FONT_PATH)))
    pdf = canvas.Canvas(str(ROOT / "statement_dec_jan.pdf"), pagesize=A4)
    _width, height = A4
    pages = [ROWS[:3], ROWS[3:]]
    for page_index, page_rows in enumerate(pages):
        y = height - 45
        if page_index == 0:
            pdf.setFont("SyntheticUnicodeB", 9)
            pdf.drawString(28, y, PERIOD)
            y -= 24
            pdf.drawString(28, y, "Previous Balance EUR 100,00")
            y -= 24
        else:
            pdf.setFont("SyntheticUnicodeB", 9)
            pdf.drawString(28, y, "Balance Brought Forward EUR 110,00")
            y -= 24
        draw_header(pdf, y)
        y -= 21
        for row in page_rows:
            values = [row["date_source"], row["description"], row["branch"] or "", row["amount_source"], row["value_date_source"]]
            for (_label, x), value in zip(COLUMNS, values):
                if value:
                    pdf.setFont("SyntheticUnicodeB", 8)
                    if row.get("wrapped") and x == 100:
                        pdf.drawString(x, y, "Synthetic wrapped service charge")
                        pdf.drawString(x + 6, y - 9, "continued reference")
                    else:
                        pdf.drawString(x, y, value)
            y -= 24
        if page_index == 0:
            pdf.setFont("SyntheticUnicodeB", 9)
            pdf.drawString(28, 40, "Balance Carried Forward EUR 110,00")
        else:
            pdf.setFont("SyntheticUnicodeB", 9)
            pdf.drawString(28, y - 4, "New Balance EUR 110,00")
        if page_index < len(pages) - 1:
            pdf.showPage()
    pdf.save()

    expected = {
        "layout": "B",
        "statement_period": {"start": "2025-12-15", "end": "2026-01-15"},
        "opening_balance": "100.00",
        "closing_balance": "110.00",
        "forward_pairs": [{"carried": "110.00", "brought": "110.00", "matches": True}],
        "transactions": ROWS,
    }
    (ROOT / "statement_dec_jan.expected.json").write_text(
        json.dumps(expected, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )


if __name__ == "__main__":
    main()
