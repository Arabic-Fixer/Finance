from pathlib import Path

import pdfplumber
import pytest

FIXTURES = Path(__file__).parent / "fixtures"
ARABIC_FIXTURES = ["arabic_only", "mixed_arabic_english", "arabic_indic_negative", "rtl_mirrored"]


@pytest.mark.parametrize("name", ARABIC_FIXTURES)
def test_pdfplumber_extracts_words_from_each_arabic_fixture(name):
    with pdfplumber.open(FIXTURES / f"{name}.pdf") as pdf:
        words = pdf.pages[0].extract_words()
    assert words
    assert any(any("\u0600" <= char <= "\ufefc" for char in word["text"]) for word in words)


def test_raw_words_for_mirrored_rtl_transaction_row():
    with pdfplumber.open(FIXTURES / "rtl_mirrored.pdf") as pdf:
        words = pdf.pages[0].extract_words()
    row = [word for word in words if 100 <= word["top"] <= 115]
    cells = [(word["text"], round(word["x0"], 1), round(word["top"], 1)) for word in row]
    assert any("ﻱﺪﻘﻧ" in word["text"] for word in row)
    assert any("2026-01-01" == word["text"] for word in row)
