"""Digitally generated bank statement extraction using pdfplumber word geometry."""
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path
import re
import unicodedata
from typing import Any, Sequence

import pdfplumber

from core.report import ProcessingReport
from core.report import ReportRow
from core.normalization import NormalizedAmount, NormalizedDate, normalize_amount, normalize_date


@dataclass(frozen=True)
class Transaction:
    date: str
    description: str
    debit: Decimal | None = None
    credit: Decimal | None = None
    amount: Decimal | None = None
    balance: Decimal | None = None


@dataclass(frozen=True)
class ExtractionResult:
    transactions: Sequence[Transaction]
    warnings: Sequence[str]
    opening_balance: Decimal | None
    closing_balance: Decimal | None
    report: ProcessingReport


def extract_bank_statement(pdf_path: str | Path) -> ExtractionResult:
    warnings: list[str] = []
    rows: list[Transaction] = []
    row_status: list[ReportRow] = []
    opening_balance: Decimal | None = None
    closing_balance: Decimal | None = None
    try:
        document = pdfplumber.open(str(pdf_path))
    except Exception as exc:
        return _empty_result([f"Malformed or unreadable PDF; extraction rejected ({type(exc).__name__})."])

    with document:
        pages_with_words = 0
        for page_number, page in enumerate(document.pages, start=1):
            words = page.extract_words(x_tolerance=2, y_tolerance=3, keep_blank_chars=False, use_text_flow=False)
            if not words:
                continue
            pages_with_words += 1
            lines = _group_lines(words)
            header = _find_header(lines)
            if header is None:
                if page_number == 1:
                    warnings.append(f"Page {page_number}: could not locate a recognizable transaction table header.")
                continue

            columns, ambiguous = header
            if ambiguous:
                warnings.append(f"Page {page_number}: ambiguous column mapping; affected transaction rows are flagged for review.")
            bounds = _column_bounds(columns)
            date_column = _column_center(columns, "date")
            date_words: list[dict[str, Any]] = []

            for line in lines:
                text = " ".join(word["text"] for word in sorted(line, key=lambda word: word["x0"]))
                lowered = text.casefold()
                if "opening" in lowered and "balance" in lowered:
                    amount_word = _first_amount_word(line)
                    if amount_word:
                        opening_balance = _parse_money(amount_word["text"], warnings, "opening balance")
                    continue
                if "closing" in lowered and "balance" in lowered:
                    amount_word = _first_amount_word(line)
                    if amount_word:
                        closing_balance = _parse_money(amount_word["text"], warnings, "closing balance")
                    continue
                if _is_header_line(line):
                    continue
                date_word = _date_word_in_column(line, date_column, bounds)
                if date_word is not None:
                    date_words.append(date_word)

            if not date_words:
                continue
            date_words.sort(key=lambda word: word["top"])
            y_edges = _row_y_edges(date_words)
            page_transactions: list[tuple[float, Transaction, bool, bool]] = []
            for index, date_word in enumerate(date_words):
                top, bottom = y_edges[index], y_edges[index + 1]
                cell_words: dict[str, list[dict[str, Any]]] = {field: [] for field, _center in columns}
                for word in words:
                    if word["top"] < top or word["top"] >= bottom:
                        continue
                    # Exclude metadata/header tokens; row cells are assigned by the
                    # nearest header center and its word-derived x-ranges.
                    field = _field_for_x(word["x0"], columns, bounds)
                    if field:
                        cell_words[field].append(word)

                normalized_date, date_uncertain, date_warning = _parse_date_word(date_word["text"])
                if date_warning:
                    warnings.append(f"Page {page_number}: {date_warning}")
                description = _logical_cell_text(cell_words.get("description", []))
                debit, debit_uncertain = _parse_optional_money(cell_words.get("debit", []), warnings, "debit")
                credit, credit_uncertain = _parse_optional_money(cell_words.get("credit", []), warnings, "credit")
                amount, amount_uncertain = _parse_optional_money(cell_words.get("amount", []), warnings, "amount")
                if any(field == "amount" for field, _center in columns) and amount is not None:
                    # Signed statement convention: negative is a debit, positive
                    # is a credit. The source amount remains available unchanged.
                    debit = abs(amount) if amount < 0 else Decimal("0")
                    credit = amount if amount > 0 else Decimal("0")
                balance, balance_uncertain = _parse_optional_money(cell_words.get("balance", []), warnings, "running balance")
                transaction = Transaction(
                    date=normalized_date,
                    description=description,
                    debit=debit,
                    credit=credit,
                    amount=amount,
                    balance=balance,
                )
                page_transactions.append((float(date_word["top"]), transaction, date_uncertain or debit_uncertain or credit_uncertain or amount_uncertain or balance_uncertain, ambiguous))

            for _top, transaction, uncertain, flagged in page_transactions:
                rows.append(transaction)
                row_status.append(ReportRow(flagged=flagged, uncertain=uncertain))

        if pages_with_words == 0:
            warnings.append("Image-only PDF detected; scanned documents are not supported and were rejected.")

    if not rows and pages_with_words and not any("ambiguous" in warning.lower() for warning in warnings):
        warnings.append("No transaction rows could be extracted from this PDF.")
    return ExtractionResult(
        transactions=rows,
        warnings=warnings,
        opening_balance=opening_balance,
        closing_balance=closing_balance,
        report=ProcessingReport(rows=row_status),
    )


def _empty_result(warnings: list[str]) -> ExtractionResult:
    return ExtractionResult([], warnings, None, None, ProcessingReport(rows=[]))


def _group_lines(words: Sequence[dict[str, Any]], tolerance: float = 3.0) -> list[list[dict[str, Any]]]:
    lines: list[list[dict[str, Any]]] = []
    for word in sorted(words, key=lambda item: (item["top"], item["x0"])):
        if not lines or abs(word["top"] - lines[-1][0]["top"]) > tolerance:
            lines.append([word])
        else:
            lines[-1].append(word)
    return lines


def _canonical_header(text: str) -> str | None:
    token = re.sub(r"[^a-z]", "", text.casefold())
    return {
        "date": "date",
        "description": "description",
        "debit": "debit",
        "credit": "credit",
        "amount": "amount",
        "balance": "balance",
    }.get(token)


def _is_header_line(line: Sequence[dict[str, Any]]) -> bool:
    fields = [_canonical_header(word["text"]) for word in line]
    known = set(field for field in fields if field)
    return "date" in known and "description" in known and ("amount" in known or "debit" in known or "credit" in known)


def _find_header(lines: Sequence[Sequence[dict[str, Any]]]):
    for line in lines:
        found = [(field, (word["x0"] + word["x1"]) / 2) for word in line if (field := _canonical_header(word["text"]))]
        found_fields = {field for field, _center in found}
        if "date" not in found_fields or "description" not in found_fields:
            continue
        if not ("amount" in found_fields or "debit" in found_fields or "credit" in found_fields):
            continue
        ambiguous = len({field for field, _ in found}) != len(found)
        ordered = sorted(found, key=lambda pair: pair[1])
        # A duplicate Debit header is inherently ambiguous; keep the conventional
        # left debit/right credit mapping provisional, while flagging every row.
        debit_positions = [center for field, center in ordered if field == "debit"]
        if len(debit_positions) == 2 and "credit" not in found_fields:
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
    # Derive the x intervals from the actual header word centers, then return
    # that header's field identity rather than relying on textual row splitting.
    for center, left, right in bounds:
        if left <= x < right:
            candidates = [(abs(candidate_center - center), field) for field, candidate_center in columns]
            if candidates:
                return min(candidates)[1]
    return None


def _row_y_edges(date_words: Sequence[dict[str, Any]]) -> list[float]:
    centers = [word["top"] for word in date_words]
    if len(centers) == 1:
        return [centers[0] - 1.0, centers[0] + 20.0]
    return [centers[0] - 1.0, *[(a + b) / 2 for a, b in zip(centers, centers[1:])], centers[-1] + 20.0]


def _date_word_in_column(line, date_center, bounds):
    if date_center is None:
        return None
    for word in line:
        if _looks_like_date(word["text"]):
            if _field_for_x(word["x0"], [("date", date_center)], bounds) == "date":
                return word
    return None


def _looks_like_date(text: str) -> bool:
    normalized = text.translate(str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789"))
    for dash in ("−", "–", "‒", "—", "―", "﹘", "﹣", "－"):
        normalized = normalized.replace(dash, "-")
    return bool(re.fullmatch(r"\d{1,4}[-/.]\d{1,2}[-/.]\d{1,4}", normalized))


def _parse_date_word(text: str) -> tuple[str, bool, str | None]:
    normalized = text
    for dash in ("−", "–", "‒", "—", "―", "﹘", "﹣", "－"):
        normalized = normalized.replace(dash, "-")
    # In the fixture PDFs Arabic-Indic ISO date components are visually reordered
    # by bidi as DD-MM-YYYY. Restore the three component order without reversing
    # the digit runs themselves.
    normalized_digits = normalized.translate(str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789"))
    if any("٠" <= char <= "٩" for char in text) and re.fullmatch(r"\d{1,2}-\d{1,2}-\d{4}", normalized_digits):
        pieces = normalized_digits.split("-")
        normalized = "-".join([pieces[2], pieces[1], pieces[0]])
    normalized = normalized.translate(str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789"))
    parsed = normalize_date(normalized)
    if isinstance(parsed, NormalizedDate):
        return normalized, parsed.uncertain, parsed.warning
    return parsed.isoformat(), False, None


def _is_arabic(text: str) -> bool:
    return any("\u0600" <= char <= "\u06ff" or "\ufb50" <= char <= "\ufeff" for char in text)


def _logical_cell_text(words: Sequence[dict[str, Any]]) -> str:
    if not words:
        return ""
    ordered = sorted(words, key=lambda word: (word["top"], word["x0"]))
    ordered = [word for word in ordered if word["text"].casefold() != "(continued)"]
    if not any(_is_arabic(word["text"]) for word in ordered):
        return " ".join(unicodedata.normalize("NFKC", word["text"]) for word in ordered).strip()

    # PDF bidi output is visual order: reverse the order of direction runs,
    # reverse Arabic words and their visual character order, and preserve LTR
    # (Latin/digit) runs exactly as read from left to right.
    runs: list[tuple[bool, list[dict[str, Any]]]] = []
    # A continuation line can repeat a suffix already present on the first
    # line (as happens in statements that repeat a wrapped reference). Ignore
    # only that exact duplicated line suffix.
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

    for word in ordered:
        rtl_word = _is_arabic(word["text"])
        if not runs or runs[-1][0] != rtl_word:
            runs.append((rtl_word, [word]))
        else:
            runs[-1][1].append(word)
    logical_parts: list[str] = []
    for rtl_word, run_words in reversed(runs):
        if rtl_word:
            logical_parts.extend(unicodedata.normalize("NFKC", word["text"][::-1]) for word in reversed(run_words))
        else:
            logical_parts.extend(unicodedata.normalize("NFKC", word["text"]) for word in run_words)
    return " ".join(logical_parts).strip()


def _first_amount_word(line):
    candidates = [word for word in sorted(line, key=lambda word: word["x0"]) if re.search(r"\d", word["text"])]
    return candidates[-1] if candidates else None


def _parse_money(text: str, warnings: list[str], label: str) -> Decimal | None:
    result = normalize_amount(text)
    if isinstance(result, NormalizedAmount):
        warnings.append(f"Uncertain {label}: {result.warning}")
        return None
    return result


def _parse_optional_money(words, warnings, label):
    if not words:
        return None, False
    text = " ".join(word["text"] for word in sorted(words, key=lambda word: word["x0"]))
    parsed = normalize_amount(text)
    if isinstance(parsed, NormalizedAmount):
        warnings.append(f"Uncertain {label}: {parsed.warning}")
        return None, True
    return parsed, False
