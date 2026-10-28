"""Generate synthetic statement PDFs plus expected, field-keyed JSON.

Run from the repository root with `.venv/bin/python tests/make_fixtures.py`.
"""
from __future__ import annotations

import json
from decimal import Decimal
from pathlib import Path
from typing import Any

import arabic_reshaper
from bidi.algorithm import get_display
from reportlab.lib.pagesizes import A4
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas

ROOT = Path(__file__).parent / "fixtures"
ARABIC_FONT = Path("/System/Library/Fonts/Supplemental/Arial Unicode.ttf")
PAGE_WIDTH, PAGE_HEIGHT = A4


def draw_cell(pdf: canvas.Canvas, x: float, y: float, text: str, font: str, size: int = 9) -> None:
    """Shape/reorder only this cell's text when it contains Arabic."""
    cell_text = str(text)
    if any("\u0600" <= char <= "\u06ff" for char in cell_text):
        cell_text = get_display(arabic_reshaper.reshape(cell_text))
    pdf.setFont(font, size)
    pdf.drawString(x, y, cell_text)


def western_to_arabic_digits(value: str) -> str:
    return value.translate(str.maketrans("0123456789,.-", "٠١٢٣٤٥٦٧٨٩٬٫−"))


def money_text(value: Decimal, localized: bool = False, thousands: bool = False) -> str:
    text = f"{value:,.2f}" if thousands else f"{value:.2f}"
    if not thousands:
        text = text.replace(",", "")
    return western_to_arabic_digits(text) if localized else text


def date_text(index: int, localized: bool = False) -> str:
    value = f"2026-01-{index:02d}"
    return western_to_arabic_digits(value) if localized else value


def build_rows(case: dict[str, Any]) -> tuple[list[dict[str, str | None]], Decimal, Decimal]:
    opening = Decimal("10000.00")
    balance = opening
    rows: list[dict[str, str | None]] = []
    localized = case.get("arabic_digits", False)
    descriptions = case.get("descriptions") or [
        "Supplier payment", "Customer transfer", "Bank fee", "Cash deposit",
        "Office supplies", "Service charge", "Client invoice", "Travel expense",
    ]
    for index in range(1, 9):
        if index == 1:
            debit_value, credit_value = Decimal("0"), Decimal("1250.50")
        elif index == 2:
            debit_value, credit_value = Decimal("125.25"), Decimal("0")
        elif index == 3:
            debit_value, credit_value = Decimal("0"), Decimal("0")
        elif index % 2 == 0:
            debit_value, credit_value = Decimal("42.10"), Decimal("0")
        else:
            debit_value, credit_value = Decimal("0"), Decimal("87.35")

        balance += credit_value - debit_value
        desc = descriptions[(index - 1) % len(descriptions)]
        if case.get("wrapped") and index == 4:
            desc = "Monthly electricity bill with long reference 12345"
        debit_display = money_text(debit_value, localized, thousands=(index == 2))
        credit_display = money_text(credit_value, localized, thousands=(index == 1))
        if case["layout"] != "signed" and index != 3:
            debit_display = debit_display if debit_value else None
            credit_display = credit_display if credit_value else None
        row: dict[str, str | None] = {
            "date": date_text(index, localized),
            "description": desc,
            "debit": debit_display,
            "credit": credit_display,
            "amount": None,
            "balance": money_text(balance, localized, thousands=(index == 1)),
        }
        if case["layout"] == "signed":
            signed = credit_value - debit_value
            row["amount"] = money_text(signed, localized, thousands=(index == 1))
        rows.append(row)
    actual_closing = balance
    reported_closing = actual_closing - Decimal("31.00") if case.get("wrong_closing") else actual_closing
    return rows, opening, reported_closing


CASES: list[dict[str, Any]] = [
    {"name": "single_page", "layout": "ltr"},
    {"name": "multi_page", "layout": "ltr", "pages": 2},
    {"name": "wrapped_description", "layout": "ltr", "wrapped": True},
    {"name": "repeated_headers", "layout": "ltr", "repeat_headers": True, "pages": 2},
    {"name": "signed_amount", "layout": "signed"},
    {"name": "arabic_only", "layout": "ltr", "descriptions": ["إيداع نقدي", "سحب من الحساب"]},
    {"name": "mixed_arabic_english", "layout": "ltr", "descriptions": ["شراء مواد Office supplies", "تحويل Client transfer"]},
    {"name": "arabic_indic_negative", "layout": "signed", "arabic_digits": True, "descriptions": ["سحب صراف ATM"]},
    {"name": "wrong_closing_balance", "layout": "ltr", "wrong_closing": True},
    {"name": "rtl_mirrored", "layout": "rtl", "descriptions": ["إيداع نقدي", "تحويل وارد"]},
    {"name": "ambiguous_columns", "layout": "ambiguous"},
]

LTR_COLUMNS = [
    ("Date", 42, "date"),
    ("Description", 130, "description"),
    ("Debit", 340, "debit"),
    ("Credit", 405, "credit"),
    ("Balance", 480, "balance"),
]
RTL_COLUMNS = [
    ("Balance", 42, "balance"),
    ("Credit", 115, "credit"),
    ("Debit", 185, "debit"),
    ("Description", 255, "description"),
    ("Date", 500, "date"),
]
SIGNED_COLUMNS = [
    ("Date", 42, "date"),
    ("Description", 140, "description"),
    ("Amount", 390, "amount"),
    ("Balance", 485, "balance"),
]


def columns_for(case: dict[str, Any]):
    if case["layout"] == "rtl":
        return RTL_COLUMNS
    if case["layout"] == "signed":
        return SIGNED_COLUMNS
    if case["layout"] == "ambiguous":
        return [("Date", 42, "date"), ("Description", 130, "description"),
                ("Debit", 340, "debit"), ("Debit", 405, "credit"), ("Balance", 480, "balance")]
    return LTR_COLUMNS


def draw_table_header(pdf: canvas.Canvas, columns, y: float, font: str) -> None:
    for label, x, _field in columns:
        draw_cell(pdf, x, y, label, font, 8)


def draw_statement(case: dict[str, Any], font: str) -> None:
    rows, opening, closing = build_rows(case)
    path = ROOT / f"{case['name']}.pdf"
    pdf = canvas.Canvas(str(path), pagesize=A4)
    columns = columns_for(case)
    page_count = case.get("pages", 1)
    chunks = [rows[i::page_count] for i in range(page_count)]
    # Use contiguous chunks rather than interleaved rows.
    per_page = (len(rows) + page_count - 1) // page_count
    chunks = [rows[i * per_page:(i + 1) * per_page] for i in range(page_count)]
    for page_index, page_rows in enumerate(chunks):
        y = PAGE_HEIGHT - 48
        draw_cell(pdf, 42, y, f"Synthetic Bank Statement: {case['name']}", font)
        y -= 20
        draw_cell(pdf, 42, y, f"Opening balance: {money_text(opening)}", font)
        y -= 24
        draw_table_header(pdf, columns, y, font)
        y -= 18
        for row_index, row in enumerate(page_rows):
            for _label, x, field in columns:
                value = row[field]
                if field in ("debit", "credit", "amount") and row.get("amount") is not None and case["layout"] == "signed":
                    value = row["amount"]
                if value is None:
                    value = ""
                if case.get("wrapped") and row_index == 3 and field == "description":
                    draw_cell(pdf, x, y, "Monthly electricity bill with long", font)
                    draw_cell(pdf, x + 8, y - 10, "reference 12345", font, 8)
                    continue
                draw_cell(pdf, x, y, value, font)
            y -= 22
        if case.get("repeat_headers") and page_index < page_count - 1:
            y -= 4
            draw_table_header(pdf, columns, y, font)
        if page_index == page_count - 1:
            y -= 10
            draw_cell(pdf, 42, y, f"Closing balance: {money_text(closing)}", font)
        if page_index < page_count - 1:
            pdf.showPage()
    pdf.save()
    expected = {
        "layout": case["layout"],
        "opening_balance": money_text(opening),
        "closing_balance": money_text(closing),
        "wrong_closing_difference": "-31.00" if case.get("wrong_closing") else None,
        "ambiguous_columns": case["layout"] == "ambiguous",
        "transactions": [
            {**row, "date": f"2026-01-{index:02d}"}
            for index, row in enumerate(rows, start=1)
        ],
    }
    (ROOT / f"{case['name']}.expected.json").write_text(
        json.dumps(expected, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )


def main() -> None:
    ROOT.mkdir(parents=True, exist_ok=True)
    if not ARABIC_FONT.exists():
        raise RuntimeError(f"Required Unicode font for Arabic fixtures not found: {ARABIC_FONT}")
    pdfmetrics.registerFont(TTFont("FixtureUnicode", str(ARABIC_FONT)))
    for case in CASES:
        draw_statement(case, "FixtureUnicode")
    (ROOT / "malformed.pdf").write_bytes(b"This is deliberately not a PDF document.\n")
    (ROOT / "malformed.expected.json").write_text(
        json.dumps({"rejected": True, "warning_contains": "malformed"}, indent=2) + "\n", encoding="utf-8"
    )
    from PIL import Image, ImageDraw
    from reportlab.lib.utils import ImageReader
    image = Image.new("RGB", (900, 500), "white")
    painter = ImageDraw.Draw(image)
    painter.text((40, 50), "SCANNED STYLE SYNTHETIC STATEMENT", fill="black")
    painter.text((40, 110), "Opening balance 100.00", fill="black")
    painter.text((40, 160), "2026-10-01 | Deposit | 10.00 | 110.00", fill="black")
    painter.text((40, 210), "Closing balance 110.00", fill="black")
    image_pdf = canvas.Canvas(str(ROOT / "image_only.pdf"), pagesize=A4)
    image_pdf.drawImage(ImageReader(image), 40, 450, width=500, height=280)
    image_pdf.save()
    (ROOT / "image_only.expected.json").write_text(
        json.dumps({"rejected": True, "warning_contains": "image-only"}, indent=2) + "\n", encoding="utf-8"
    )


if __name__ == "__main__":
    main()
