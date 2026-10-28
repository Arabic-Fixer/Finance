import json
from decimal import Decimal
from pathlib import Path

import pytest

FIXTURES = Path(__file__).parent / "fixtures"
VALID_NAMES = [
    "single_page", "multi_page", "wrapped_description", "repeated_headers",
    "signed_amount", "arabic_only", "mixed_arabic_english",
    "arabic_indic_negative", "wrong_closing_balance", "rtl_mirrored",
    "ambiguous_columns",
]

DIGIT_TRANSLATION = str.maketrans("٠١٢٣٤٥٦٧٨٩٬٫−", "0123456789,.-")


def decimal_value(value):
    if value in (None, ""):
        return Decimal("0")
    normalized = str(value).translate(DIGIT_TRANSLATION).replace(",", "")
    return Decimal(normalized)


@pytest.mark.parametrize("name", VALID_NAMES)
def test_expected_fixture_balance_arithmetic(name):
    expected = json.loads((FIXTURES / f"{name}.expected.json").read_text(encoding="utf-8"))
    total = decimal_value(expected["opening_balance"])
    for row in expected["transactions"]:
        if row["amount"] is not None:
            total += decimal_value(row["amount"])
        else:
            total += decimal_value(row["credit"]) - decimal_value(row["debit"])
    difference = decimal_value(expected["closing_balance"]) - total
    if name == "wrong_closing_balance":
        assert difference == Decimal(expected["wrong_closing_difference"]) == Decimal("-31.00")
    else:
        assert difference == Decimal("0")


@pytest.mark.parametrize("name", VALID_NAMES)
def test_valid_expected_statements_have_six_to_twelve_running_balance_rows(name):
    expected = json.loads((FIXTURES / f"{name}.expected.json").read_text(encoding="utf-8"))
    assert 6 <= len(expected["transactions"]) <= 12
    if name != "signed_amount":
        assert all(row["balance"] not in (None, "") for row in expected["transactions"])
