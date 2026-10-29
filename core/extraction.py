"""Digitally generated statement extraction using pdfplumber word geometry."""
from __future__ import annotations

from collections import Counter
from dataclasses import InitVar, dataclass, replace
from datetime import date
from decimal import Decimal
import json
from collections import Counter
from pathlib import Path
import re
import unicodedata
from typing import Any, Sequence

import pdfplumber

from core.normalization import (
    LedgerAmount,
    NormalizedAmount,
    NormalizedDate,
    normalize_amount,
    normalize_date,
    parse_ledger_amount,
)
from core.report import ProcessingReport, ReportRow
from core.validation import BalanceValidation, validate_balance

MIN_STATEMENT_ROWS = 3
MIN_TEXT_COVERAGE = 0.0001
_DIGIT_TRANSLATION = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "01234567890123456789")
_HEADER_SYNONYMS = json.loads((Path(__file__).parent / "config" / "header_synonyms.json").read_text(encoding="utf-8"))
_HEADER_LOOKUP: dict[str, str] = {}
for _header_field, _aliases in _HEADER_SYNONYMS.items():
    for _alias in _aliases:
        _token = re.sub(r"[^\w/]", "", unicodedata.normalize("NFKC", _alias).casefold(), flags=re.UNICODE)
        _HEADER_LOOKUP[_token] = _header_field
        if any("\u0600" <= char <= "\u08ff" for char in _token):
            _HEADER_LOOKUP[_token[::-1]] = _header_field


class _TrailingTextSlot:
    __slots__ = ("_trailing_text",)


@dataclass(frozen=True, slots=True, repr=False)
class Transaction(_TrailingTextSlot):
    date: str
    description: str
    debit: Decimal | None = None
    credit: Decimal | None = None
    amount: Decimal | None = None
    balance: Decimal | None = None
    source_index: str | None = None
    value_date: str | None = None
    transaction_number: str | None = None
    direction: str | None = None
    uncertainty_reasons: tuple[str, ...] = ()
    branch: str | None = None
    raw_amounts: tuple[tuple[str, str], ...] = ()
    flagged_reasons: tuple[str, ...] = ()
    trailing_text: InitVar[str | None] = None

    def __post_init__(self, trailing_text: str | None) -> None:
        object.__setattr__(self, "_trailing_text", trailing_text)

    def __repr__(self) -> str:
        return "Transaction(<content omitted>)"

    def __reduce_ex__(self, protocol: int) -> object:
        raise TypeError("Transaction objects cannot be serialized generically.")

    @property
    def reason(self) -> str:
        """Layout-neutral alias for the source transaction description."""
        return self.description


# InitVar keeps this content out of dataclasses.fields/asdict; the private
# inherited slot keeps it out of vars() and the generated representation.
Transaction.trailing_text = property(lambda self: self._trailing_text)  # type: ignore[assignment]


@dataclass(frozen=True)
class SequenceCheck:
    gaps: tuple[str, ...] = ()
    duplicates: tuple[str, ...] = ()
    invalid: tuple[str, ...] = ()

    @property
    def passed(self) -> bool:
        return not self.gaps and not self.duplicates and not self.invalid


@dataclass(frozen=True)
class ForwardLineCheck:
    pairs_checked: int = 0
    mismatches: int = 0

    @property
    def passed(self) -> bool:
        return self.mismatches == 0


def check_source_sequence(indexes: Sequence[str | int | None]) -> SequenceCheck:
    values = [str(index).strip() for index in indexes if index is not None and str(index).strip()]
    try:
        numeric = [int(value) for value in values]
    except ValueError:
        invalid = tuple(value for value in values if not value.isdigit())
        return SequenceCheck(invalid=invalid)
    counts = Counter(numeric)
    duplicates = tuple(str(value) for value in sorted(key for key, count in counts.items() if count > 1))
    gaps = ()
    if numeric:
        gaps = tuple(str(value) for value in range(min(numeric), max(numeric) + 1) if value not in counts)
    return SequenceCheck(gaps=gaps, duplicates=duplicates)


@dataclass(frozen=True)
class ExtractionResult:
    transactions: Sequence[Transaction]
    warnings: Sequence[str]
    opening_balance: Decimal | None
    closing_balance: Decimal | None
    report: ProcessingReport
    sequence_check: SequenceCheck | None = None
    balance_check: BalanceValidation | None = None
    forward_line_check: ForwardLineCheck | None = None
    status: str = "accepted"


def extract_bank_statement(pdf_path: str | Path) -> ExtractionResult:
    warnings: list[str] = []
    transactions: list[Transaction] = []
    statuses: list[ReportRow] = []
    opening_balance: Decimal | None = None
    closing_balance: Decimal | None = None
    carried_value: Decimal | None = None
    pending_carried_value: Decimal | None = None
    forward_pairs = 0
    forward_mismatches = 0
    statement_period: tuple[Any, Any] | None = None
    structure_rows_with_amount: int = 0
    trailing_text_line_count = 0
    try:
        document = pdfplumber.open(str(pdf_path))
    except Exception as exc:
        return _empty_result([f"Malformed or unreadable PDF; extraction rejected ({type(exc).__name__})."])

    with document:
        pages_with_words = 0
        needs_ocr_pages: list[int] = []
        active_columns: list[tuple[str, float]] | None = None
        active_ambiguous = False
        page_rows_data: list[tuple[Any, ...]] = []
        document_date_values: list[str] = []
        document_amount_values: list[str] = []
        page_inputs = []
        footer_occurrences: dict[tuple[str, int], set[int]] = {}
        for page_number, page in enumerate(document.pages, start=1):
            words = page.extract_words(x_tolerance=2, y_tolerance=3, keep_blank_chars=False, use_text_flow=False)
            usable_text = _has_usable_text_layer(page, words)
            lines = _group_lines(words) if usable_text else []
            page_inputs.append((page, words, lines, usable_text))
            if not usable_text:
                continue
            for line in lines:
                if max(word["bottom"] for word in line) < page.height * 0.9:
                    continue
                signature = _line_signature(line)
                position = round(min(word["top"] for word in line) / page.height, 2)
                footer_occurrences.setdefault((signature, position), set()).add(page_number)
        repeated_footer_locations = {
            key for key, page_numbers in footer_occurrences.items() if len(page_numbers) >= 2
        }

        for page_number, (page, words, lines, usable_text) in enumerate(page_inputs, start=1):
            if not usable_text:
                needs_ocr_pages.append(page_number)
                continue
            pages_with_words += 1
            if statement_period is None:
                statement_period = _parse_statement_period(page.extract_text() or "")

            for line in lines:
                line_text = " ".join(word["text"] for word in sorted(line, key=lambda word: word["x0"])).casefold()
                if _is_carried_forward_line(line_text):
                    value = _first_amount_word(line)
                    carried_value = _parse_balance(value["text"], warnings, "carried-forward balance") if value else None
                    if pending_carried_value is not None and carried_value is not None:
                        forward_pairs += 1
                        if pending_carried_value != carried_value:
                            forward_mismatches += 1
                    pending_carried_value = carried_value
                elif _is_brought_forward_line(line_text):
                    value = _first_amount_word(line)
                    brought_value = _parse_balance(value["text"], warnings, "brought-forward balance") if value else None
                    if pending_carried_value is not None and brought_value is not None:
                        forward_pairs += 1
                        if pending_carried_value != brought_value:
                            forward_mismatches += 1
                            warnings.append("Carried-forward and brought-forward balance values differ.")
                        pending_carried_value = None
                elif _is_opening_balance_line(line_text):
                    value = _first_amount_word(line)
                    if value:
                        opening_balance = _parse_balance(value["text"], warnings, "opening balance")
                elif _is_closing_balance_line(line_text):
                    value = _first_amount_word(line)
                    if value:
                        closing_balance = _parse_balance(value["text"], warnings, "closing balance")

            found_header = _find_header(lines)
            if found_header:
                active_columns, active_ambiguous = found_header
                if active_ambiguous:
                    warnings.append(f"Page {page_number}: ambiguous column mapping; affected rows are flagged for review.")
            elif active_columns is None:
                if page_number == 1:
                    warnings.append(f"Page {page_number}: could not locate a recognizable transaction table header.")
                continue
            # A headerless page after a recognized table inherits that table's
            # word-coordinate mapping until another header is encountered.
            columns = active_columns
            ambiguous = active_ambiguous
            bounds = _column_bounds(columns)
            date_center = _column_center(columns, "date")
            source_center = _column_center(columns, "source_index")
            anchors: list[tuple[dict[str, Any], dict[str, Any] | None]] = []

            for line in lines:
                if _is_header_line(line):
                    continue
                date_word = _word_in_column(line, date_center, columns, bounds, _looks_like_date)
                source_word = _word_in_column(line, source_center, columns, bounds, _looks_like_source_index) if source_center is not None else None
                if date_word is not None and (source_center is None or source_word is not None):
                    anchors.append((date_word, source_word))

            if not anchors:
                continue
            anchors.sort(key=lambda pair: pair[0]["top"])
            row_edges = _row_y_edges([date_word for date_word, _source_word in anchors])
            balance_line_bottoms = [
                max(word["bottom"] for word in line)
                for line in lines
                if min(word["top"] for word in line) > anchors[-1][0]["top"]
                and _is_balance_line(_line_signature(line))
            ]
            balance_line_bottom = max(balance_line_bottoms, default=None)
            ignored_word_ids = {
                id(word)
                for line in lines
                if _is_nontransaction_decoration(line)
                or _is_repeated_footer_line(line, page, repeated_footer_locations)
                or _is_below_balance_line(line, columns, bounds, balance_line_bottom)
                for word in line
            }
            final_anchor_top = anchors[-1][0]["top"]
            trailing_text_ids, trailing_bottom, trailing_count = _classify_final_description_lines(
                lines, columns, bounds, final_anchor_top, ignored_word_ids,
            )
            trailing_text_line_count += trailing_count
            if trailing_bottom is not None:
                row_edges[-1] = max(row_edges[-1], trailing_bottom + 1)
            page_rows_data.append((
                page_number, words, lines, columns, bounds, ambiguous, anchors,
                row_edges, ignored_word_ids, trailing_text_ids,
            ))
            document_date_values.extend(date_word["text"] for date_word, _source_word in anchors)
            for index in range(len(anchors)):
                top, bottom = row_edges[index], row_edges[index + 1]
                unanchored_numeric_ids = _unanchored_financial_word_ids(
                    lines, columns, bounds, top, bottom,
                    anchors[index][0], anchors[index][1], ignored_word_ids,
                )
                value_date_words = [
                    word for word in words
                    if top <= word["top"] < bottom
                    and _field_for_x(word["x0"], columns, bounds) == "value_date"
                ]
                if value_date_words:
                    document_date_values.append(_cell_text(value_date_words))
                amount_words = [
                    word for word in words
                    if top <= word["top"] < bottom
                    and _field_for_x(word["x0"], columns, bounds) in {"amount", "debit", "credit"}
                    and id(word) not in unanchored_numeric_ids
                ]
                if amount_words:
                    structure_rows_with_amount += 1
                    if any(_field_for_x(word["x0"], columns, bounds) == "amount" for word in amount_words):
                        document_amount_values.append(_cell_text(amount_words))

        date_first = _infer_day_first(document_date_values)
        amount_locale = _infer_amount_locale(document_amount_values)
        for page_number, words, lines, columns, bounds, ambiguous, anchors, row_edges, ignored_word_ids, trailing_text_ids in page_rows_data:
            page_rows: list[tuple[Transaction, bool, bool]] = []

            for index, (date_word, source_word) in enumerate(anchors):
                top, bottom = row_edges[index], row_edges[index + 1]
                cell_words: dict[str, list[dict[str, Any]]] = {field: [] for field, _center in columns}
                for word in words:
                    if id(word) in ignored_word_ids:
                        continue
                    if word["top"] < top or word["top"] >= bottom:
                        continue
                    field = _field_for_x(word["x0"], columns, bounds)
                    if field:
                        cell_words.setdefault(field, []).append(word)

                original_money_text = {
                    field: _cell_text(cell_words.get(field, []))
                    for field in ("amount", "debit", "credit", "balance")
                }
                unanchored_numeric_ids = _unanchored_financial_word_ids(
                    lines, columns, bounds, top, bottom, date_word, source_word, ignored_word_ids
                )
                unanchored_fields = {
                    field for field in ("amount", "debit", "credit", "balance")
                    if any(
                        id(word) in unanchored_numeric_ids
                        and _field_for_x(word["x0"], columns, bounds) == field
                        for word in cell_words.get(field, [])
                    )
                }
                if unanchored_numeric_ids:
                    for field in cell_words:
                        cell_words[field] = [
                            word for word in cell_words[field]
                            if id(word) not in unanchored_numeric_ids
                        ]
                    warnings.append("Unanchored numeric content in a financial cell was withheld and flagged.")

                trailing_description = index == len(anchors) - 1 and bool(trailing_text_ids)

                normalized_date, date_uncertain, date_warning = _parse_date_word(
                    date_word["text"], day_first=date_first, statement_period=statement_period
                )
                if date_warning:
                    warnings.append(f"Page {page_number}: uncertain transaction date.")
                description_words = [
                    word for word in cell_words.get("description", [])
                    if id(word) not in trailing_text_ids
                ]
                trailing_words = [
                    word for word in cell_words.get("description", [])
                    if id(word) in trailing_text_ids
                ]
                description, text_order_uncertain = _logical_cell_text(description_words)
                trailing_text, trailing_order_uncertain = _logical_cell_text(trailing_words)
                uncertainty_reasons: set[str] = set()
                if unanchored_numeric_ids:
                    uncertainty_reasons.add("unanchored_numeric_cell")
                if trailing_description:
                    pass
                if text_order_uncertain or trailing_order_uncertain:
                    uncertainty_reasons.add("text_order")
                    warnings.append("Uncertain Arabic text order; source text was preserved and the row flagged.")
                if date_uncertain:
                    uncertainty_reasons.add(_date_reason(date_word["text"], date_warning))
                debit, debit_uncertain = _parse_optional_money(cell_words.get("debit", []), warnings, "debit", amount_locale)
                credit, credit_uncertain = _parse_optional_money(cell_words.get("credit", []), warnings, "credit", amount_locale)
                amount, direction, amount_uncertain, amount_reason = _parse_amount_cell(
                    cell_words.get("amount", []), warnings, amount_locale
                )
                if debit_uncertain or credit_uncertain or amount_uncertain:
                    uncertainty_reasons.add(amount_reason or "amount_locale")
                if amount is not None and direction:
                    if direction == "D":
                        debit, credit = abs(amount), None
                    else:
                        debit, credit = None, abs(amount)
                elif amount is not None:
                    debit = abs(amount) if amount < 0 else Decimal("0")
                    credit = amount if amount > 0 else Decimal("0")
                balance, balance_uncertain = _parse_optional_money(cell_words.get("balance", []), warnings, "running balance", amount_locale)
                value_date, value_date_uncertain = _parse_optional_date(
                    cell_words.get("value_date", []), date_first, statement_period
                )
                if value_date_uncertain:
                    uncertainty_reasons.add("year_uncertain" if _is_yearless_date(_cell_text(cell_words.get("value_date", []))) else "date_format")
                if balance_uncertain:
                    uncertainty_reasons.add("amount_locale")
                transaction_number = _cell_text(cell_words.get("transaction_number", [])) or None
                source_index = _cell_text(cell_words.get("source_index", [])) or None
                raw_amounts = tuple(
                    (field, original_money_text[field] if field in unanchored_fields else source_value)
                    for field in ("amount", "debit", "credit", "balance")
                    if (source_value := (original_money_text[field] if field in unanchored_fields else _cell_text(cell_words.get(field, []))))
                )
                if source_word is not None:
                    source_index = source_word["text"]

                transaction = Transaction(
                    date=normalized_date,
                    description=description,
                    debit=debit,
                    credit=credit,
                    amount=amount,
                    balance=balance,
                    source_index=source_index,
                    value_date=value_date,
                    transaction_number=transaction_number,
                    direction=direction,
                    uncertainty_reasons=tuple(sorted(uncertainty_reasons)),
                    branch=_cell_text(cell_words.get("branch", [])) or None,
                    raw_amounts=raw_amounts,
                    flagged_reasons=("trailing_text",) if trailing_description else (),
                    trailing_text=trailing_text or None,
                )
                uncertain = date_uncertain or debit_uncertain or credit_uncertain or amount_uncertain or balance_uncertain or value_date_uncertain or text_order_uncertain or trailing_order_uncertain or bool(unanchored_numeric_ids)
                page_rows.append((transaction, ambiguous or date_uncertain or value_date_uncertain or debit_uncertain or credit_uncertain or amount_uncertain or balance_uncertain or text_order_uncertain or bool(unanchored_numeric_ids) or trailing_description, uncertain))

            for transaction, flagged, uncertain in page_rows:
                transactions.append(transaction)
                statuses.append(ReportRow(flagged=flagged, uncertain=uncertain))

        if trailing_text_line_count:
            warnings.append(f"trailing_text_lines:{trailing_text_line_count}")

        if pages_with_words == 0:
            return _needs_ocr_result(needs_ocr_pages)

    if structure_rows_with_amount < MIN_STATEMENT_ROWS:
        if pages_with_words == 0:
            warnings = [warning for warning in warnings if "image-only" in warning.casefold()]
            if not warnings:
                warnings.append("Unsupported document type: no transaction table detected.")
        else:
            warnings = ["Unsupported document type: no transaction table detected."]
        return ExtractionResult(
            transactions=[],
            warnings=warnings,
            opening_balance=None,
            closing_balance=None,
            report=ProcessingReport(rows=[]),
            status="unsupported_document_type",
        )

    if not transactions and pages_with_words and not any("ambiguous" in warning.casefold() for warning in warnings):
        warnings.append("No transaction rows could be extracted from this PDF.")

    report = ProcessingReport(rows=statuses)
    sequence = check_source_sequence([row.source_index for row in transactions]) if any(row.source_index for row in transactions) else None
    balance_check = _validate_extracted_balances(opening_balance, closing_balance, transactions, report)
    forward_check = ForwardLineCheck(forward_pairs, forward_mismatches)
    result_status = "accepted"
    if needs_ocr_pages:
        result_status = "incomplete"
        page_list = ", ".join(str(page) for page in needs_ocr_pages)
        page_label = "page" if len(needs_ocr_pages) == 1 else "pages"
        warnings.append(
            f"Needs OCR: {page_label} {page_list} have no usable text; their rows are unavailable and the balance check is incomplete."
        )
        if balance_check is None:
            balance_check = validate_balance(
                opening=opening_balance,
                credits=[row.credit for row in transactions if row.credit is not None],
                debits=[row.debit for row in transactions if row.debit is not None],
                closing=closing_balance,
            )
        balance_check = replace(
            balance_check,
            passed=False,
            explanation=f"Balance check incomplete: {page_label} {page_list} have no usable text layer.",
            status="incomplete",
        )
    if balance_check is not None and not balance_check.passed:
        warnings.append("Balance check failed; the difference is available in the balance check result.")
    return ExtractionResult(
        transactions=transactions,
        warnings=warnings,
        opening_balance=opening_balance,
        closing_balance=closing_balance,
        report=report,
        sequence_check=sequence,
        balance_check=balance_check,
        forward_line_check=forward_check,
        status=result_status,
    )


def _empty_result(warnings: list[str]) -> ExtractionResult:
    return ExtractionResult(
        [], warnings, None, None, ProcessingReport(rows=[]), status="unsupported_document_type"
    )


def _has_usable_text_layer(page, words: Sequence[dict[str, Any]]) -> bool:
    if not words or page.width <= 0 or page.height <= 0:
        return False
    text_area = sum(
        max(0.0, word["x1"] - word["x0"]) * max(0.0, word["bottom"] - word["top"])
        for word in words
    )
    return text_area / (page.width * page.height) >= MIN_TEXT_COVERAGE


def _needs_ocr_result(page_numbers: Sequence[int] = ()) -> ExtractionResult:
    page_list = ", ".join(str(page) for page in page_numbers) or "unknown"
    return ExtractionResult(
        transactions=[],
        warnings=[f"Needs OCR: image-only or negligible-text PDF on page(s) {page_list}; no usable text layer was detected."],
        opening_balance=None,
        closing_balance=None,
        report=ProcessingReport(rows=[]),
        status="needs_ocr",
    )


def _group_lines(words: Sequence[dict[str, Any]], tolerance: float = 3.0) -> list[list[dict[str, Any]]]:
    lines: list[list[dict[str, Any]]] = []
    for word in sorted(words, key=lambda item: (item["top"], item["x0"])):
        if not lines or abs(word["top"] - lines[-1][0]["top"]) > tolerance:
            lines.append([word])
        else:
            lines[-1].append(word)
    return lines


def _header_tokens(text: str) -> str:
    normalized = unicodedata.normalize("NFKC", str(text)).casefold()
    normalized = re.sub(r"[\u064b-\u065f\u0670\u06d6-\u06ed]", "", normalized)
    return re.sub(r"[^\w/]", "", normalized, flags=re.UNICODE)


def _canonical_header(text: str) -> str | None:
    token = _header_tokens(text)
    return _HEADER_LOOKUP.get(token)


def _header_fields(line: Sequence[dict[str, Any]]) -> list[tuple[str, float]]:
    words = sorted(line, key=lambda word: word["x0"])
    found: list[tuple[str, float]] = []
    index = 0
    while index < len(words):
        matched = False
        for size in (3, 2, 1):
            if index + size > len(words):
                continue
            span = words[index:index + size]
            field = _canonical_header("".join(word["text"] for word in span))
            if field:
                found.append((field, (span[0]["x0"] + span[-1]["x1"]) / 2))
                index += size
                matched = True
                break
        if not matched:
            index += 1
    return found


def _is_header_line(line: Sequence[dict[str, Any]]) -> bool:
    fields = [field for field, _center in _header_fields(line)]
    known = set(fields)
    return "date" in known and "description" in known and bool({"amount", "debit", "credit"} & known)


def _is_nontransaction_decoration(line: Sequence[dict[str, Any]]) -> bool:
    text = " ".join(word["text"] for word in sorted(line, key=lambda word: word["x0"]))
    normalized = unicodedata.normalize("NFKC", text).casefold().strip()
    normalized = re.sub(r"\s+", " ", normalized)
    if re.fullmatch(r"(?:page\s+)?\d+\s*(?:of|/)\s*\d+", normalized):
        return True
    if re.fullmatch(r"page\s+\d+", normalized):
        return True
    return any(
        re.fullmatch(pattern, normalized)
        for pattern in (
            r"(?:more transactions continue(?: on (?:the )?(?:next|following) (?:page|sheet))?|continuation of (?:entries|transactions)(?: on (?:the )?(?:next|following) (?:page|sheet))?|continued(?: on (?:the )?(?:next|following) (?:page|sheet)))(?: (?:page )?\d+ (?:of|/) \d+)?",
        )
    )


def _line_signature(line: Sequence[dict[str, Any]]) -> str:
    text = " ".join(word["text"] for word in sorted(line, key=lambda word: word["x0"]))
    return re.sub(r"\s+", " ", unicodedata.normalize("NFKC", text).casefold().strip())


def _is_repeated_footer_line(line, page, repeated_locations) -> bool:
    if not line or max(word["bottom"] for word in line) < page.height * 0.9:
        return False
    signature = _line_signature(line)
    position = round(min(word["top"] for word in line) / page.height, 2)
    return (signature, position) in repeated_locations


def _is_balance_line(text: str) -> bool:
    return (
        _is_opening_balance_line(text)
        or _is_closing_balance_line(text)
        or _is_carried_forward_line(text)
        or _is_brought_forward_line(text)
    )


def _is_below_balance_line(line, columns, bounds, balance_line_bottom) -> bool:
    if balance_line_bottom is None or not line:
        return False
    if min(word["top"] for word in line) <= balance_line_bottom:
        return False
    return {_field_for_x(word["x0"], columns, bounds) for word in line} == {"description"}


def _classify_final_description_lines(
    lines, columns, bounds, anchor_top, ignored_word_ids,
):
    """Collect every unrecognized description-only line below the final row."""
    trailing_ids: set[int] = set()
    trailing_bottom = None
    trailing_count = 0
    for line in sorted(lines, key=lambda value: value[0]["top"]):
        line_words = [word for word in line if id(word) not in ignored_word_ids]
        if not line_words:
            continue
        line_top = min(word["top"] for word in line_words)
        if line_top <= anchor_top:
            continue
        fields = {_field_for_x(word["x0"], columns, bounds) for word in line_words}
        if fields != {"description"}:
            continue
        trailing_ids.update(id(word) for word in line_words)
        line_bottom = max(word["bottom"] for word in line_words)
        trailing_bottom = max(trailing_bottom or line_bottom, line_bottom)
        trailing_count += 1
    return trailing_ids, trailing_bottom, trailing_count


def _unanchored_financial_word_ids(
    lines, columns, bounds, top, bottom, date_word, source_word, ignored_word_ids
):
    """Find standalone numeric cell text inside a row that has no date/index anchor."""
    anchor_ids = {id(date_word)}
    if source_word is not None:
        anchor_ids.add(id(source_word))
    financial_fields = {"amount", "debit", "credit", "balance"}
    unanchored_ids: set[int] = set()
    for line in lines:
        line_words = [word for word in line if id(word) not in ignored_word_ids]
        if not line_words or any(id(word) in anchor_ids for word in line_words):
            continue
        line_top = min(word["top"] for word in line_words)
        if line_top < top or line_top >= bottom:
            continue
        for field in financial_fields:
            field_words = [
                word for word in line_words
                if _field_for_x(word["x0"], columns, bounds) == field
            ]
            if field_words and all(_looks_like_numeric_cell(word["text"]) for word in field_words):
                unanchored_ids.update(id(word) for word in field_words)
    return unanchored_ids


def _looks_like_numeric_cell(text: str) -> bool:
    value = text.strip()
    return bool(
        re.fullmatch(r"(?=.*\d)[\d.,٬٫'’+\-−–—()dDcC]+", value, flags=re.UNICODE)
    )


def _find_header(lines: Sequence[Sequence[dict[str, Any]]]):
    for index, line in enumerate(lines):
        found = _header_fields(line)
        fields = {field for field, _center in found}
        if "date" not in fields or "description" not in fields:
            continue
        # Some statement tables place a wrapped unit label on its own line.
        # Associate nearby header words by page coordinates, never body rows.
        base_top = line[0]["top"]
        for nearby in lines:
            if nearby is line or abs(nearby[0]["top"] - base_top) > 18:
                continue
            nearby_text = " ".join(word["text"] for word in nearby).casefold()
            if any(marker in nearby_text for marker in ("brought forward", "carried forward", "previous balance", "new balance", "opening balance", "closing balance")):
                continue
            for field, center in _header_fields(nearby):
                if field not in fields:
                    found.append((field, center))
                    fields.add(field)
        if not ({"amount", "debit", "credit"} & fields):
            continue
        ambiguous = len({field for field, _center in found}) != len(found)
        ordered = sorted(found, key=lambda pair: pair[1])
        debit_positions = [center for field, center in ordered if field == "debit"]
        if len(debit_positions) == 2 and "credit" not in fields:
            ordered = [(field, center) for field, center in ordered if field != "debit"]
            ordered.extend([("debit", debit_positions[0]), ("credit", debit_positions[1])])
            ordered.sort(key=lambda pair: pair[1])
        return ordered, ambiguous
    return None


def _column_bounds(columns):
    centers = sorted(center for _field, center in columns)
    edges = [float("-inf")]
    edges.extend((left + right) / 2 for left, right in zip(centers, centers[1:]))
    edges.append(float("inf"))
    return list(zip(centers, edges[:-1], edges[1:]))


def _column_center(columns, field: str):
    positions = [center for name, center in columns if name == field]
    return positions[0] if positions else None


def _field_for_x(x: float, columns, bounds):
    for center, left, right in bounds:
        if left <= x < right:
            candidates = [(abs(candidate_center - center), field) for field, candidate_center in columns]
            if candidates:
                return min(candidates)[1]
    return None


def _word_in_column(line, center, columns, bounds, predicate):
    if center is None:
        return None
    for word in line:
        if predicate(word["text"]) and _field_for_x(word["x0"], columns, bounds) == _field_at_center(center, columns):
            return word
    return None


def _field_at_center(center, columns):
    return min(columns, key=lambda pair: abs(pair[1] - center))[0]


def _row_y_edges(anchor_words: Sequence[dict[str, Any]]) -> list[float]:
    centers = [word["top"] for word in anchor_words]
    if len(centers) == 1:
        return [centers[0] - 1.0, centers[0] + 20.0]
    return [centers[0] - 1.0, *[(left + right) / 2 for left, right in zip(centers, centers[1:])], centers[-1] + 20.0]


def _looks_like_date(text: str) -> bool:
    value = _normalize_dash_variants(text.translate(_DIGIT_TRANSLATION))
    return bool(re.fullmatch(r"(?:\d{1,4}[-/.]\d{1,2}[-/.]\d{1,4}|\d{1,2}[-/.]\d{1,2})", value))


def _looks_like_source_index(text: str) -> bool:
    return text.strip().isdigit()


def _normalize_dash_variants(value: str) -> str:
    for dash in ("−", "–", "‒", "—", "―", "﹘", "﹣", "－"):
        value = value.replace(dash, "-")
    return value


def _infer_day_first(values: Sequence[str]) -> bool | None:
    observed: set[bool] = set()
    for value in values:
        normalized = _normalize_dash_variants(value.translate(_DIGIT_TRANSLATION))
        match = re.fullmatch(r"(\d{1,2})[/.-](\d{1,2})[/.-](?:\d{2}|\d{4})", normalized)
        if not match:
            continue
        first, second = int(match.group(1)), int(match.group(2))
        if first > 12 and second <= 12:
            observed.add(True)
        elif second > 12 and first <= 12:
            observed.add(False)
    return observed.pop() if len(observed) == 1 else None


def _infer_amount_locale(values: Sequence[str]) -> str | None:
    """Infer a European decimal convention from document-wide comma decimals."""
    for value in values:
        without_direction = re.sub(r"\s*[dDcC]\s*$", "", value).strip()
        if re.search(r",\d{2}$", without_direction):
            return "european"
    return None


def _is_yearless_date(text: str) -> bool:
    normalized = _normalize_dash_variants(text.translate(_DIGIT_TRANSLATION))
    return bool(re.fullmatch(r"\d{1,2}[/.-]\d{1,2}", normalized))


def _date_reason(text: str, warning: str | None) -> str:
    normalized = _normalize_dash_variants(text.translate(_DIGIT_TRANSLATION))
    return "year_uncertain" if _is_yearless_date(text) or re.fullmatch(r"\d{1,2}[/.-]\d{1,2}[/.-]\d{2}", normalized) else "date_format"


def _parse_statement_period(text: str):
    date_pattern = re.compile(r"\d{1,2}[/.]\d{1,2}[/.]\d{4}")
    for line in text.splitlines():
        if "period" not in line.casefold():
            continue
        dates = date_pattern.findall(line)
        if len(dates) < 2:
            continue
        start = normalize_date(dates[0], day_first=True)
        end = normalize_date(dates[1], day_first=True)
        if not isinstance(start, NormalizedDate) and not isinstance(end, NormalizedDate) and end >= start:
            return start, end
    return None


def _resolve_yearless_date(text: str, period):
    if period is None:
        return None
    normalized = text.translate(_DIGIT_TRANSLATION)
    match = re.fullmatch(r"(\d{1,2})[/.-](\d{1,2})", _normalize_dash_variants(normalized))
    if not match:
        return None
    day, month = map(int, match.groups())
    start, end = period
    candidates = []
    for year in range(start.year, end.year + 1):
        try:
            candidate = date(year, month, day)
        except ValueError:
            continue
        if start <= candidate <= end:
            candidates.append(candidate)
    if len(candidates) != 1:
        return None
    return candidates[0].isoformat()


def _resolve_two_digit_year_date(text: str, period):
    if period is None:
        return None
    normalized = _normalize_dash_variants(text.translate(_DIGIT_TRANSLATION))
    match = re.fullmatch(r"(\d{1,2})[/.-](\d{1,2})[/.-](\d{2})", normalized)
    if not match:
        return None
    day, month, year_suffix = map(int, match.groups())
    start, end = period
    candidates = []
    for year in range(start.year, end.year + 1):
        if year % 100 != year_suffix:
            continue
        try:
            candidate = date(year, month, day)
        except ValueError:
            continue
        if start <= candidate <= end:
            candidates.append(candidate)
    return candidates[0].isoformat() if len(candidates) == 1 else None


def _parse_date_word(
    text: str, *, day_first: bool | None = None, statement_period=None
) -> tuple[str, bool, str | None]:
    if _is_yearless_date(text):
        resolved = _resolve_yearless_date(text, statement_period)
        if resolved is None:
            return text, True, "Statement period is missing or does not resolve this yearless date."
        return resolved, False, None
    two_digit_year = _resolve_two_digit_year_date(text, statement_period)
    if two_digit_year is not None:
        return two_digit_year, False, None
    normalized = _normalize_dash_variants(text)
    normalized_digits = normalized.translate(_DIGIT_TRANSLATION)
    has_arabic_digits = any("٠" <= char <= "٩" or "۰" <= char <= "۹" for char in text)
    if has_arabic_digits and re.fullmatch(r"\d{1,2}-\d{1,2}-\d{4}", normalized_digits):
        # With RTL Arabic-Indic numerals, bidi rendering reverses the three
        # hyphen-separated numeric runs; restore their logical component order.
        parts = normalized_digits.split("-")
        normalized_digits = "-".join((parts[2], parts[1], parts[0]))
    parsed = normalize_date(normalized_digits, day_first=day_first)
    if isinstance(parsed, NormalizedDate):
        return normalized_digits, parsed.uncertain, parsed.warning
    return parsed.isoformat(), False, None


def _is_arabic(text: str) -> bool:
    return any("\u0600" <= char <= "\u06ff" or "\ufb50" <= char <= "\ufeff" for char in text)


def _logical_cell_text(words: Sequence[dict[str, Any]]) -> tuple[str, bool]:
    if not words:
        return "", False
    ordered = sorted(words, key=lambda word: (word["top"], word["x0"]))
    ordered = [word for word in ordered if word["text"].casefold() != "(continued)"]
    lines: list[list[dict[str, Any]]] = []
    for word in ordered:
        if not lines or abs(word["top"] - lines[-1][0]["top"]) > 3:
            lines.append([word])
        else:
            lines[-1].append(word)
    ordered = []
    prior_tokens: list[str] = []
    for line in lines:
        line = sorted(line, key=lambda word: word["x0"])
        tokens = [word["text"] for word in line]
        if prior_tokens and len(tokens) <= len(prior_tokens) and prior_tokens[-len(tokens):] == tokens:
            continue
        ordered.extend(line)
        prior_tokens.extend(tokens)

    if not any(_is_arabic(word["text"]) for word in ordered):
        return " ".join(unicodedata.normalize("NFKC", word["text"]) for word in ordered).strip(), False

    arabic_order = _arabic_presentation_order(ordered)
    if arabic_order == "ambiguous":
        # Base Arabic glyphs do not tell us whether the PDF encoded logical
        # Unicode or pre-reversed visual order. Preserve extracted order and
        # flag it instead of silently reversing it.
        return " ".join(unicodedata.normalize("NFKC", word["text"]) for word in ordered).strip(), True

    if arabic_order == "logical":
        return " ".join(unicodedata.normalize("NFKC", word["text"]) for word in ordered).strip(), False

    runs: list[tuple[bool, list[dict[str, Any]]]] = []
    for word in ordered:
        rtl_word = _is_arabic(word["text"])
        if not runs or runs[-1][0] != rtl_word:
            runs.append((rtl_word, [word]))
        else:
            runs[-1][1].append(word)
    logical_parts: list[str] = []
    for rtl_word, run_words in reversed(runs):
        if rtl_word:
            logical_parts.extend(_logicalize_visual_arabic_word(word["text"]) for word in reversed(run_words))
        else:
            logical_parts.extend(unicodedata.normalize("NFKC", word["text"]) for word in run_words)
    return " ".join(logical_parts).strip(), False


def _arabic_presentation_order(words: Sequence[dict[str, Any]]) -> str:
    logical_score = 0
    visual_score = 0
    found_forms = False
    for word in words:
        ranks = []
        for char in word["text"]:
            if not ("\ufb50" <= char <= "\ufdff" or "\ufe70" <= char <= "\ufeff"):
                continue
            found_forms = True
            name = unicodedata.name(char, "")
            if "INITIAL FORM" in name:
                ranks.append(1)
            elif "MEDIAL FORM" in name:
                ranks.append(2)
            elif "FINAL FORM" in name:
                ranks.append(3)
        for left, right in zip(ranks, ranks[1:]):
            logical_score += right > left
            visual_score += right < left
    if not found_forms or logical_score == visual_score:
        return "ambiguous"
    return "logical" if logical_score > visual_score else "visual"


def _logicalize_visual_arabic_word(text: str) -> str:
    normalized = unicodedata.normalize("NFKC", text)
    parts: list[str] = []
    run: list[str] = []
    rtl_run: bool | None = None
    for char in normalized:
        bidi = unicodedata.bidirectional(char)
        is_rtl = bidi in {"R", "AL", "NSM"}
        if rtl_run is None or is_rtl == rtl_run:
            run.append(char)
            rtl_run = is_rtl
        else:
            part = "".join(run)
            parts.append(part[::-1] if rtl_run else part)
            run = [char]
            rtl_run = is_rtl
    if run:
        part = "".join(run)
        parts.append(part[::-1] if rtl_run else part)
    return "".join(parts)


def _cell_text(words: Sequence[dict[str, Any]]) -> str:
    return " ".join(word["text"] for word in sorted(words, key=lambda word: word["x0"])).strip()


def _first_amount_word(line):
    candidates = [word for word in sorted(line, key=lambda word: word["x0"]) if re.search(r"\d", word["text"])]
    return candidates[-1] if candidates else None


def _is_opening_balance_line(text: str) -> bool:
    return "balance" in text and ("opening" in text or "previous" in text)


def _is_closing_balance_line(text: str) -> bool:
    return "balance" in text and ("closing" in text or "new gross" in text or "new balance" in text)


def _parse_balance(text: str, warnings: list[str], label: str) -> Decimal | None:
    parsed = normalize_amount(text)
    if isinstance(parsed, NormalizedAmount):
        warnings.append(f"Uncertain {label} value.")
        return None
    return parsed


def _parse_optional_money(words, warnings, label, locale=None):
    if not words:
        return None, False
    text = _cell_text(words)
    result = normalize_amount(text, locale=locale)
    if isinstance(result, NormalizedAmount):
        warnings.append(f"Uncertain {label} value.")
        return None, True
    return result, False


def _parse_amount_cell(words, warnings, locale=None):
    if not words:
        return None, None, False, None
    text = _cell_text(words)
    if re.search(r"[dDcC]\s*$", text):
        parsed: LedgerAmount = parse_ledger_amount(text, locale=locale)
        if parsed.uncertain:
            warnings.append("Ambiguous or uncertain ledger amount.")
            reason = "sign" if parsed.warning and "sign conflicts" in parsed.warning else "amount_locale"
            return None, parsed.direction, True, reason
        return parsed.amount, parsed.direction, False, None
    result = normalize_amount(text, locale=locale)
    if isinstance(result, NormalizedAmount):
        warnings.append("Ambiguous or uncertain transaction amount.")
        return None, None, True, "amount_locale"
    return result, None, False, None


def _parse_optional_date(words, day_first, statement_period=None):
    if not words:
        return None, False
    value = _cell_text(words)
    normalized, uncertain, _warning = _parse_date_word(value, day_first=day_first, statement_period=statement_period)
    return normalized, uncertain


def _is_carried_forward_line(text: str) -> bool:
    return "balance" in text and "carried forward" in text


def _is_brought_forward_line(text: str) -> bool:
    return "balance" in text and "brought forward" in text


def _validate_extracted_balances(opening, closing, transactions, report):
    if opening is None or closing is None or not transactions:
        return None
    affecting = sum(
        1 for row in transactions
        if {"amount_locale", "sign", "unanchored_numeric_cell"} & set(row.uncertainty_reasons)
    )
    credits = [row.credit for row in transactions if row.credit is not None]
    debits = [row.debit for row in transactions if row.debit is not None]
    checked = validate_balance(opening=opening, credits=credits, debits=debits, closing=closing)
    explanation = checked.explanation
    passed = checked.passed
    if affecting:
        passed = False
        explanation = (
            f"Balance check is inconclusive: {affecting} row(s) have amount or sign uncertainty. "
            f"The exact difference from known values (reported minus expected) is {checked.difference}."
        )
    return BalanceValidation(passed, checked.expected_closing, checked.reported_closing, checked.difference, explanation, affecting)
