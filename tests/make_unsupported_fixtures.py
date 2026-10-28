"""Create invented documents that must be rejected as non-statements."""
from __future__ import annotations

import json
from pathlib import Path

from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas


ROOT = Path(__file__).parent / "fixtures" / "unsupported"


def text(pdf, x, y, value, size=10):
    pdf.setFont("Helvetica", size)
    pdf.drawString(x, y, value)


def make_people(path):
    pdf = canvas.Canvas(str(path), pagesize=A4)
    text(pdf, 50, 790, "People and Payment Amount")
    for index, (person, amount) in enumerate([
        ("Mira Example", "12.00"), ("Noor Sample", "18.50"),
        ("Alex Fiction", "7.25"), ("Sam Imaginary", "4.00"),
    ]):
        text(pdf, 60, 750 - index * 28, person)
        text(pdf, 360, 750 - index * 28, amount)
    pdf.save()


def make_letter(path):
    pdf = canvas.Canvas(str(path), pagesize=A4)
    text(pdf, 55, 780, "A Short Synthetic Letter")
    text(pdf, 55, 740, "This invented note contains no transaction table.")
    text(pdf, 55, 720, "It is ordinary prose for a structural rejection test.")
    pdf.save()


def make_invoice(path):
    pdf = canvas.Canvas(str(path), pagesize=A4)
    text(pdf, 50, 790, "Synthetic Invoice")
    text(pdf, 50, 770, "Invoice Date: 04/05/2026")
    for label, x in [("Item", 50), ("Quantity", 280), ("Unit Price", 370), ("Amount", 480)]:
        text(pdf, x, 730, label, 8)
    for index, row in enumerate([
        ("Fictional service", "1", "10.00", "10.00"),
        ("Imaginary material", "2", "3.00", "6.00"),
        ("Sample delivery", "1", "4.00", "4.00"),
    ]):
        for (_label, x), value in zip([(None, 50), (None, 280), (None, 370), (None, 480)], row):
            text(pdf, x, 705 - index * 22, value, 8)
    text(pdf, 420, 620, "Total 20.00")
    pdf.save()


def make_single_entry(path):
    pdf = canvas.Canvas(str(path), pagesize=A4)
    for label, x in [("Date", 50), ("Transaction", 150), ("Amount", 450)]:
        text(pdf, x, 750, label, 8)
    for value, x in [("04/05/2026", 50), ("One synthetic entry", 150), ("5.00", 450)]:
        text(pdf, x, 725, value, 8)
    pdf.save()


def main():
    ROOT.mkdir(parents=True, exist_ok=True)
    cases = {
        "people_payments": make_people,
        "plain_letter": make_letter,
        "invoice_lines": make_invoice,
        "single_entry": make_single_entry,
    }
    for name, create in cases.items():
        create(ROOT / f"{name}.pdf")
        expected = {
            "status": "unsupported_document_type",
            "rows_extracted": 0,
            "warning_contains": "unsupported document type",
        }
        (ROOT / f"{name}.expected.json").write_text(
            json.dumps(expected, indent=2) + "\n", encoding="utf-8"
        )


if __name__ == "__main__":
    main()
