import json
from decimal import Decimal
from pathlib import Path

import core.extraction as extraction
import core.normalization as normalization
from core.extraction import extract_bank_statement

FIXTURE_DIR = Path(__file__).parent / "fixtures" / "layout_a"
PDF_PATH = FIXTURE_DIR / "ledger_multi_page.pdf"
EXPECTED = json.loads((FIXTURE_DIR / "ledger_multi_page.expected.json").read_text(encoding="utf-8"))


def test_layout_a_keeps_source_indexes_and_duplicate_looking_rows():
    result = extract_bank_statement(PDF_PATH)
    indexes = [getattr(row, "source_index", None) for row in result.transactions]
    assert indexes == [row["source_index"] for row in EXPECTED["transactions"]]
    assert len(result.transactions) == 9
    assert result.transactions[2].reason == result.transactions[3].reason
    assert result.transactions[2].amount == result.transactions[3].amount
    assert indexes[2] != indexes[3]


def test_headerless_continuation_pages_are_extracted_and_footer_ignored():
    result = extract_bank_statement(PDF_PATH)
    assert len(result.transactions) == 9
    assert all("synthetic business footer" not in row.reason.casefold() for row in result.transactions)


def test_layout_a_maps_direction_and_dates_from_header_columns():
    result = extract_bank_statement(PDF_PATH)
    assert result.transactions[0].date == "2026-10-23"
    assert result.transactions[0].debit == Decimal("100.00")
    assert result.transactions[0].credit is None
    assert result.transactions[1].credit == Decimal("200.00")
    assert result.transactions[1].debit is None


def test_ambiguous_european_amount_is_not_guessed_and_is_reported():
    result = extract_bank_statement(PDF_PATH)
    row = next(row for row in result.transactions if row.source_index == "5")
    assert row.amount is None
    assert result.report.rows_flagged >= 1
    assert result.report.rows_uncertain >= 1
    assert any("ambiguous" in warning.casefold() for warning in result.warnings)


def test_source_sequence_reports_gap_and_duplicate_indexes():
    check_source_sequence = getattr(extraction, "check_source_sequence")
    check = check_source_sequence(["1", "2", "3", "4", "5", "6", "7", "9", "10"])
    assert check.gaps == ("8",)
    assert check.duplicates == ()
    duplicate_check = check_source_sequence(["1", "2", "2", "3"])
    assert duplicate_check.duplicates == ("2",)


def test_layout_a_date_context_accepts_unpadded_day_month_year():
    parsed = normalization.normalize_date("7/10/2026", day_first=True)
    assert parsed.isoformat() == "2026-10-07"


def test_ledger_amount_suffix_and_european_decimal_separator():
    parse_ledger_amount = getattr(normalization, "parse_ledger_amount")
    parsed = parse_ledger_amount("1.234,56 D")
    assert parsed.amount == Decimal("-1234.56")
    assert parsed.direction == "D"
    assert parsed.uncertain is False


def test_ambiguous_thousands_or_decimal_with_suffix_is_uncertain():
    parse_ledger_amount = getattr(normalization, "parse_ledger_amount")
    parsed = parse_ledger_amount("1.149 D")
    assert parsed.amount is None
    assert parsed.direction == "D"
    assert parsed.uncertain is True
    assert parsed.warning


def test_confusable_key_maps_greek_latin_but_preserves_original_description():
    normalized_match_key = getattr(normalization, "normalized_match_key")
    result = extract_bank_statement(PDF_PATH)
    row = next(row for row in result.transactions if row.source_index == "7")
    assert "\u0391" in row.reason
    assert normalized_match_key("Synthetic \u0391-key") == normalized_match_key("Synthetic A-key")


def test_balances_outside_table_are_reported_as_decimals():
    result = extract_bank_statement(PDF_PATH)
    assert result.opening_balance == Decimal(EXPECTED["previous_gross_balance"])
    assert result.closing_balance == Decimal(EXPECTED["new_gross_balance"])


def test_order_independent_balance_check_keeps_exact_difference():
    from core.validation import validate_balance

    left = validate_balance(
        opening=Decimal("1000.00"), credits=[Decimal("200.00"), Decimal("10.00")],
        debits=[Decimal("100.00"), Decimal("12.34")], closing=Decimal("1097.66"),
    )
    reordered = validate_balance(
        opening=Decimal("1000.00"), credits=[Decimal("10.00"), Decimal("200.00")],
        debits=[Decimal("12.34"), Decimal("100.00")], closing=Decimal("1097.66"),
    )
    assert left.passed and reordered.passed
    assert left.difference == reordered.difference == Decimal("0.00")
