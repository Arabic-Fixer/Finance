import json
import unicodedata
from decimal import Decimal
from pathlib import Path

import pdfplumber
import pytest
from bidi.algorithm import get_display

from core.extraction import extract_bank_statement

FIXTURES = Path(__file__).parent / "fixtures"
VALID_NAMES = [
    "single_page", "multi_page", "wrapped_description", "repeated_headers",
    "signed_amount", "arabic_only", "mixed_arabic_english",
    "arabic_indic_negative", "wrong_closing_balance", "rtl_mirrored",
    "ambiguous_columns",
]


def normalized_amount(value):
    if value in (None, ""):
        return None
    return Decimal(str(value).translate(str.maketrans("٠١٢٣٤٥٦٧٨٩٬٫−", "0123456789,.-")).replace(",", ""))


def western_digits(value):
    return str(value).translate(str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789"))


@pytest.mark.parametrize("name", VALID_NAMES)
def test_extracts_transactions_by_header_and_coordinate_mapping(name):
    expected = json.loads((FIXTURES / f"{name}.expected.json").read_text(encoding="utf-8"))
    result = extract_bank_statement(FIXTURES / f"{name}.pdf")
    assert len(result.transactions) == len(expected["transactions"])
    assert result.opening_balance == Decimal(expected["opening_balance"])
    assert result.closing_balance == Decimal(expected["closing_balance"])
    assert result.report.rows_extracted == len(expected["transactions"])
    for actual, truth in zip(result.transactions, expected["transactions"]):
        # The contract is field-name based, independent of each PDF's column order.
        assert actual.date == western_digits(truth["date"])
        assert unicodedata.normalize("NFKC", actual.description) == unicodedata.normalize("NFKC", truth["description"])
        for field in ("debit", "credit", "amount", "balance"):
            assert getattr(actual, field) == normalized_amount(truth[field])


def test_ambiguous_header_mapping_warns_and_flags_rows():
    result = extract_bank_statement(FIXTURES / "ambiguous_columns.pdf")
    assert any("ambiguous" in warning.lower() for warning in result.warnings)
    assert result.report.rows_flagged >= 1


@pytest.mark.parametrize(("name", "warning"), [
    ("malformed", "malformed"),
    ("image_only", "image-only"),
])
def test_rejects_unsupported_pdf_with_clear_warning(name, warning):
    result = extract_bank_statement(FIXTURES / f"{name}.pdf")
    assert result.transactions == []
    assert any(warning in item.lower() for item in result.warnings)


def test_extractor_contract_uses_pdfplumber_word_coordinates(monkeypatch):
    calls = 0
    original = pdfplumber.page.Page.extract_words

    def tracked(page, *args, **kwargs):
        nonlocal calls
        calls += 1
        return original(page, *args, **kwargs)

    monkeypatch.setattr(pdfplumber.page.Page, "extract_words", tracked)
    extract_bank_statement(FIXTURES / "rtl_mirrored.pdf")
    assert calls > 0, "extractor must locate columns from extract_words() text and coordinates"


def test_arabic_description_is_logical_unicode_after_normalization():
    result = extract_bank_statement(FIXTURES / "rtl_mirrored.pdf")
    expected = json.loads((FIXTURES / "rtl_mirrored.expected.json").read_text(encoding="utf-8"))
    assert unicodedata.normalize("NFKC", result.transactions[0].description) == unicodedata.normalize(
        "NFKC", expected["transactions"][0]["description"]
    )
