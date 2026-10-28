from decimal import Decimal

import pytest

from core.normalization import normalize_amount, normalize_date, parse_ledger_amount


@pytest.mark.parametrize(
    ("source", "expected"),
    [
        ("1,234.50", Decimal("1234.50")),
        ("١٬٢٣٤٫٥٠", Decimal("1234.50")),
        ("−١٩٫٥٠", Decimal("-19.50")),
        ("−1,250.50", Decimal("-1250.50")),
    ],
)
def test_normalize_amount_preserves_value(source, expected):
    assert normalize_amount(source) == expected


def test_ambiguous_separator_is_reported_not_guessed():
    result = normalize_amount("1.234")
    assert result.value is None
    assert result.uncertain is True
    assert result.warning


def test_normalize_iso_date():
    assert normalize_date("٢٠٢٦-٠٨-٠٢").isoformat() == "2026-08-02"


@pytest.mark.parametrize("separator", ["−", "–", "‒"])
def test_unicode_minus_and_dash_date_separators_normalize_to_iso(separator):
    assert normalize_date(f"2026{separator}01{separator}01").isoformat() == "2026-01-01"


def test_uncertain_amount_warning_does_not_echo_source_text():
    source = "SYNTHETIC_PRIVATE_AMOUNT"
    result = normalize_amount(source)

    assert result.uncertain
    assert source not in result.warning


def test_uncertain_ledger_amount_warning_does_not_echo_source_text():
    source = "SYNTHETIC_PRIVATE_LEDGER_VALUE"
    result = parse_ledger_amount(source)

    assert result.uncertain
    assert source not in result.warning


def test_uncertain_date_warning_does_not_echo_source_text():
    source = "SYNTHETIC_PRIVATE_DATE"
    result = normalize_date(source)

    assert result.uncertain
    assert source not in result.warning
