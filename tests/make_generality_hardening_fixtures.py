"""Generate synthetic extraction-hardening PDFs and expected JSON.

Run with `.venv/bin/python tests/make_generality_hardening_fixtures.py`.
All data is invented and the generator never reads local statement samples.
"""

from __future__ import annotations

import json
from pathlib import Path

from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas


ROOT = Path(__file__).parent / "fixtures" / "generality_hardening"
PAGE_WIDTH, PAGE_HEIGHT = A4


def money(value: str | None) -> str:
    return value or ""


BASE_ROWS = [
    {"date": "2026-02-01", "description": "Credit alpha", "debit": None, "credit": "125.00", "balance": "1125.00"},
    {"date": "2026-02-02", "description": "Debit beta", "debit": "10.00", "credit": None, "balance": "1115.00"},
    {"date": "2026-02-03", "description": "Credit gamma", "debit": None, "credit": "50.00", "balance": "1165.00"},
    {
        "date": "2026-02-04",
        "description": "Final transaction description extends beyond one normal line and continues through a second continuation line before ending cleanly",
        "debit": "5.00",
        "credit": None,
        "balance": "1160.00",
        "description_lines": [
            "Final transaction",
            "description extends",
            "beyond one normal",
            "line and continues",
            "through a second",
            "continuation line",
            "before ending cleanly",
        ],
    },
]


def columns_for(margin: float, gap: float) -> dict[str, float]:
    return {
        "date": margin,
        "description": margin + 94,
        "debit": margin + 278 + gap,
        "credit": margin + 352 + 2 * gap,
        "balance": margin + 430 + 3 * gap,
    }


def draw_headers(pdf: canvas.Canvas, columns: dict[str, float], y: float, size: int) -> None:
    for label, field in (("Date", "date"), ("Description", "description"), ("Debit", "debit"), ("Credit", "credit"), ("Balance", "balance")):
        pdf.setFont("Helvetica", size)
        pdf.drawString(columns[field], y, label)


def draw_row(
    pdf: canvas.Canvas,
    row: dict,
    columns: dict[str, float],
    y: float,
    size: int,
    line_spacing: float,
    *,
    long_wrap: bool = False,
) -> None:
    pdf.setFont("Helvetica", size)
    pdf.drawString(columns["date"], y, row["date"])
    if long_wrap:
        for line_index, line in enumerate(row["description_lines"]):
            pdf.drawString(columns["description"], y - line_index * line_spacing, line)
    else:
        pdf.drawString(columns["description"], y, row["description"])
    for field in ("debit", "credit", "balance"):
        text = money(row.get(field))
        if text:
            pdf.drawString(columns[field], y, text)


def draw_standard(
    name: str,
    *,
    font_size: int = 9,
    margin: float = 38,
    row_spacing: float = 25,
    column_gap: float = 0,
    line_spacing: float = 10,
    pages: int = 1,
    headerless_page_two: bool = False,
    shifted_page_two: float = 0,
    decorations: bool = False,
    long_final: bool = True,
    short_final_description: str | None = None,
    numeric_footer_first: bool = False,
    final_note: str | None = None,
    final_note_offset: float = 0,
    final_note_gap: float = 12,
    note_pages: tuple[int, ...] | None = None,
    note_at_bottom: bool = False,
    statement_balances: bool = False,
) -> list[dict]:
    path = ROOT / f"{name}.pdf"
    pdf = canvas.Canvas(str(path), pagesize=A4)
    fixture_rows = [dict(row) for row in BASE_ROWS]
    if short_final_description:
        fixture_rows[-1]["description"] = short_final_description
    per_page = (len(fixture_rows) + pages - 1) // pages
    for page_index in range(pages):
        start = page_index * per_page
        page_rows = fixture_rows[start:start + per_page]
        shift = shifted_page_two if page_index == 1 else 0
        columns = {key: value + shift for key, value in columns_for(margin, column_gap).items()}
        if statement_balances and page_index == 0:
            pdf.setFont("Helvetica", 8)
            pdf.drawString(margin, PAGE_HEIGHT - 30, "Previous Balance 1000.00")
            pdf.drawString(margin, PAGE_HEIGHT - 44, "New Balance 1160.00")
        y = PAGE_HEIGHT - margin - 52
        if not (headerless_page_two and page_index == 1):
            draw_headers(pdf, columns, y, font_size)
        y -= max(15, font_size + 9)
        for row_index, row in enumerate(page_rows):
            draw_row(
                pdf,
                row,
                columns,
                y,
                font_size,
                line_spacing,
                long_wrap=long_final and row["date"] == BASE_ROWS[-1]["date"],
            )
            if long_final and row["date"] == BASE_ROWS[-1]["date"]:
                row["_rendered_wrapped"] = True
            if numeric_footer_first and page_index == 0 and row_index == 0:
                pdf.drawString(columns["debit"], y - 8, "17")
            selected_note_pages = note_pages if note_pages is not None else (pages - 1,)
            if final_note and page_index in selected_note_pages and row_index == len(page_rows) - 1:
                note_y = 24 if note_at_bottom else y - final_note_gap
                pdf.drawString(columns["description"] + final_note_offset, note_y, final_note)
                if not note_at_bottom:
                    row["trailing_text"] = final_note
            if decorations and row_index == len(page_rows) - 1:
                footer_y = y - 11
                pdf.setFont("Helvetica", max(6, font_size - 2))
                if page_index == 0:
                    pdf.drawString(columns["description"], footer_y, "More transactions continue on next sheet")
                    pdf.drawString(columns["balance"], footer_y, f"Page {page_index + 1} of {pages}")
                else:
                    pdf.drawString(columns["description"], footer_y, "Continuation of entries")
                    pdf.drawString(columns["balance"], footer_y, f"{page_index + 1} / {pages}")
            y -= row_spacing
        if page_index < pages - 1:
            pdf.showPage()
    pdf.save()
    return fixture_rows


def draw_rotated(name: str) -> list[dict]:
    path = ROOT / f"{name}.pdf"
    pdf = canvas.Canvas(str(path), pagesize=A4)
    columns = columns_for(35, 0)
    pdf.saveState()
    pdf.translate(PAGE_WIDTH, 0)
    pdf.rotate(90)
    draw_headers(pdf, columns, 500, 9)
    y = 475
    for row in BASE_ROWS:
        draw_row(pdf, row, columns, y, 9, 10, long_wrap=False)
        y -= 25
    pdf.restoreState()
    pdf.save()
    return BASE_ROWS


def draw_side_by_side(name: str) -> list[dict]:
    pdf = canvas.Canvas(str(ROOT / f"{name}.pdf"), pagesize=A4)
    left_columns = {"date": 24, "description": 82, "debit": 174}
    right_columns = {"date": 320, "description": 378, "debit": 470}
    rows = []
    for columns in (left_columns, right_columns):
        for label, field in (("Date", "date"), ("Description", "description"), ("Debit", "debit")):
            pdf.setFont("Helvetica", 7)
            pdf.drawString(columns[field], PAGE_HEIGHT - 65, label)
    for index in range(3):
        y = PAGE_HEIGHT - 90 - index * 24
        for side, columns, offset in (("left", left_columns, 0), ("right", right_columns, 100)):
            debit = f"{10 + index + offset}.00"
            description = f"Synthetic {side} row {index + 1}"
            pdf.setFont("Helvetica", 7)
            pdf.drawString(columns["date"], y, f"2026-03-0{index + 1}")
            pdf.drawString(columns["description"], y, description)
            pdf.drawString(columns["debit"], y, debit)
            rows.append({"date": f"2026-03-0{index + 1}", "description": description, "debit": debit, "credit": None, "balance": None})
    pdf.save()
    return rows


def draw_duplicate_debit(name: str) -> list[dict]:
    pdf = canvas.Canvas(str(ROOT / f"{name}.pdf"), pagesize=A4)
    columns = {"date": 35, "description": 135, "debit_one": 320, "debit_two": 405}
    for label, field in (("Date", "date"), ("Description", "description"), ("Debit", "debit_one"), ("Debit", "debit_two")):
        pdf.setFont("Helvetica", 9)
        pdf.drawString(columns[field], PAGE_HEIGHT - 90, label)
    rows = []
    for index, (first, second) in enumerate((("10.00", "2.00"), ("5.00", ""), ("", "7.00")), 1):
        y = PAGE_HEIGHT - 115 - (index - 1) * 25
        description = f"Synthetic ambiguous debit row {index}"
        pdf.setFont("Helvetica", 9)
        pdf.drawString(columns["date"], y, f"2026-04-0{index}")
        pdf.drawString(columns["description"], y, description)
        if first:
            pdf.drawString(columns["debit_one"], y, first)
        if second:
            pdf.drawString(columns["debit_two"], y, second)
        rows.append({"date": f"2026-04-0{index}", "description": description, "debit": first, "second_debit_header_value": second})
    pdf.save()
    return rows


def write_expected(name: str, rows: list[dict], *, review_required: bool = False) -> None:
    expected_rows = []
    for row in rows:
        expected_row = {key: value for key, value in row.items() if key != "description_lines"}
        if row.get("_rendered_wrapped"):
            expected_row["description"] = row["description_lines"][0]
            expected_row["trailing_text"] = " ".join(row["description_lines"][1:])
        expected_row.pop("_rendered_wrapped", None)
        expected_rows.append(expected_row)
    expected = {
        "status": "accepted",
        "transactions": expected_rows,
        "review_required": review_required,
        "safe_rejection_statuses": ["unsupported_document_type"],
    }
    (ROOT / f"{name}.expected.json").write_text(
        json.dumps(expected, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )


def main() -> None:
    ROOT.mkdir(parents=True, exist_ok=True)
    cases = {
        "numeric_footers_alternate_continuations": draw_standard(
            "numeric_footers_alternate_continuations", pages=2, decorations=True,
            long_final=False, short_final_description="Final debit entry",
        ),
        "unrecognized_numeric_footer": draw_standard(
            "unrecognized_numeric_footer", long_final=False,
            short_final_description="Final debit entry", numeric_footer_first=True,
            statement_balances=True,
        ),
        "final_row_disclaimer": draw_standard(
            "final_row_disclaimer", long_final=False,
            short_final_description="Final debit entry",
            final_note="Synthetic accounting notice",
        ),
        "detached_final_text": draw_standard(
            "detached_final_text", long_final=False,
            short_final_description="Final debit entry",
            final_note="Synthetic accounting notice",
            final_note_offset=14, final_note_gap=50,
        ),
        "indented_continuation_12pt": draw_standard(
            "indented_continuation_12pt", row_spacing=10.8, long_final=False,
            short_final_description="Final debit entry",
            final_note="Continuation note",
            final_note_offset=12, final_note_gap=17.4,
        ),
        "detached_footer_42pt": draw_standard(
            "detached_footer_42pt", row_spacing=10.8, long_final=False,
            short_final_description="Final debit entry",
            final_note="Footer note",
            final_note_offset=42, final_note_gap=21.6,
        ),
        "nonfinal_page_trailing_text": draw_standard(
            "nonfinal_page_trailing_text", pages=2, long_final=False,
            short_final_description="Final synthetic credit",
            final_note="Synthetic note", note_pages=(0,),
        ),
        "repeated_page_disclaimer": draw_standard(
            "repeated_page_disclaimer", pages=2, long_final=False,
            short_final_description="Final synthetic credit",
            final_note="Synthetic repeated disclaimer", note_pages=(0, 1),
            note_at_bottom=True,
        ),
        "long_final_compact": draw_standard(
            "long_final_compact", font_size=7, margin=28, row_spacing=19, column_gap=3, line_spacing=9
        ),
        "long_final_large_spacing": draw_standard(
            "long_final_large_spacing", font_size=14, margin=62, row_spacing=38, column_gap=12, line_spacing=16
        ),
        "headerless_shifted_columns": draw_standard(
            "headerless_shifted_columns", pages=2, headerless_page_two=True, shifted_page_two=108, long_final=False
        ),
        "rotated_table": draw_rotated("rotated_table"),
        "side_by_side_tables": draw_side_by_side("side_by_side_tables"),
    }
    for name, rows in cases.items():
        write_expected(name, rows)
    ambiguous_rows = draw_duplicate_debit("duplicate_debit_headers")
    write_expected("duplicate_debit_headers", ambiguous_rows, review_required=True)


if __name__ == "__main__":
    main()
