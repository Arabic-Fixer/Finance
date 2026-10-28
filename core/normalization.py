"""Value-preserving date and amount normalization."""
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
import re


@dataclass(frozen=True)
class NormalizedAmount:
    value: Decimal | None
    uncertain: bool
    warning: str | None = None


@dataclass(frozen=True)
class NormalizedDate:
    value: date | None
    uncertain: bool
    warning: str | None = None


_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")
_ARABIC_MINUS = "−"
_ARABIC_DECIMAL = "٫"
_ARABIC_GROUP = "٬"


def _uncertain_amount(source: str, reason: str) -> NormalizedAmount:
    return NormalizedAmount(
        value=None,
        uncertain=True,
        warning=f"Ambiguous amount {source!r}: {reason}; value was not normalized.",
    )


def normalize_amount(source: str) -> Decimal | NormalizedAmount:
    """Return a Decimal when separators have an unambiguous interpretation.

    An ambiguous or malformed value returns a NormalizedAmount with no numeric
    value and an explicit uncertainty warning. No locale is inferred silently.
    """
    if not isinstance(source, str) or not source.strip():
        return _uncertain_amount(str(source), "empty input")

    value = source.strip().translate(_DIGITS).replace(_ARABIC_MINUS, "-")
    value = value.replace("−", "-").replace("＋", "+")
    negative_parentheses = value.startswith("(") and value.endswith(")")
    if negative_parentheses:
        value = value[1:-1].strip()
    sign = ""
    if value[:1] in {"+", "-"}:
        sign, value = value[0], value[1:]
    # Strip common currency symbols and whitespace while retaining separators.
    value = re.sub(r"[\s\u00a0\u202f$€£]+", "", value)
    if not re.fullmatch(r"[0-9.,٬٫]+", value):
        return _uncertain_amount(source, "unsupported characters or notation")

    # Arabic separators have explicit meanings and do not need locale guessing.
    if _ARABIC_DECIMAL in value or _ARABIC_GROUP in value:
        if "." in value or "," in value:
            return _uncertain_amount(source, "mixed Arabic and Western separators")
        if value.count(_ARABIC_DECIMAL) > 1:
            return _uncertain_amount(source, "multiple decimal separators")
        integer, *fraction = value.split(_ARABIC_DECIMAL)
        integer = integer.replace(_ARABIC_GROUP, ",")
        if "," in integer:
            groups = integer.split(",")
            if not (1 <= len(groups[0]) <= 3 and all(len(group) == 3 for group in groups[1:])):
                return _uncertain_amount(source, "invalid Arabic thousands grouping")
        normalized = integer.replace(",", "")
        if fraction:
            if not fraction[0].isdigit():
                return _uncertain_amount(source, "missing decimal digits")
            normalized += "." + fraction[0]
        normalized = sign + ("-" if negative_parentheses else "") + normalized
        try:
            return Decimal(normalized)
        except Exception:
            return _uncertain_amount(source, "invalid decimal amount")

    if "." in value and "," in value:
        # The rightmost separator is treated as decimal only when the other
        # separator forms valid three-digit grouping; otherwise signal review.
        decimal_sep = "." if value.rfind(".") > value.rfind(",") else ","
        group_sep = "," if decimal_sep == "." else "."
        if value.count(decimal_sep) != 1:
            return _uncertain_amount(source, "multiple possible decimal separators")
        integer, fractional = value.rsplit(decimal_sep, 1)
        groups = integer.split(group_sep)
        if not (1 <= len(groups[0]) <= 3 and all(len(group) == 3 for group in groups[1:]) and fractional.isdigit()):
            return _uncertain_amount(source, "separator grouping is unclear")
        normalized = "".join(groups) + "." + fractional
    elif "." in value or "," in value:
        separator = "." if "." in value else ","
        if value.count(separator) > 1:
            groups = value.split(separator)
            if 1 <= len(groups[0]) <= 3 and all(len(group) == 3 for group in groups[1:]):
                normalized = "".join(groups)
            else:
                return _uncertain_amount(source, "repeated separator grouping is unclear")
        else:
            left, right = value.split(separator)
            if not left.isdigit() or not right.isdigit():
                return _uncertain_amount(source, "invalid separator placement")
            if len(right) == 3 and 1 <= len(left) <= 3:
                return _uncertain_amount(source, "separator could mean thousands or a decimal mark")
            normalized = left + ("." + right if separator == "." or len(right) != 3 else right)
    else:
        normalized = value

    if negative_parentheses:
        if sign:
            return _uncertain_amount(source, "multiple sign conventions")
        sign = "-"
    try:
        return Decimal(sign + normalized)
    except Exception:
        return _uncertain_amount(source, "invalid decimal amount")


def normalize_date(source: str) -> date | NormalizedDate:
    """Parse unambiguous ISO dates; surface ambiguous numeric dates for review."""
    value = str(source).strip().translate(_DIGITS)
    for dash in ("−", "–", "‒", "—", "―", "﹘", "﹣", "－"):
        value = value.replace(dash, "-")
    iso_match = re.fullmatch(r"(\d{4})[-/.](\d{1,2})[-/.](\d{1,2})", value)
    if iso_match:
        try:
            return date(*(int(part) for part in iso_match.groups()))
        except ValueError:
            return NormalizedDate(None, True, f"Invalid calendar date {source!r}.")

    dmy_match = re.fullmatch(r"(\d{1,2})[-/.](\d{1,2})[-/.](\d{4})", value)
    if dmy_match:
        first, second, year = map(int, dmy_match.groups())
        if first <= 12 and second <= 12:
            return NormalizedDate(None, True, f"Ambiguous date {source!r}: day/month order is unclear.")
        if first > 12 and second <= 12:
            day, month = first, second
        elif second > 12 and first <= 12:
            month, day = first, second
        else:
            return NormalizedDate(None, True, f"Invalid or ambiguous date {source!r}.")
        try:
            return date(year, month, day)
        except ValueError:
            return NormalizedDate(None, True, f"Invalid calendar date {source!r}.")

    # Month names and other locale-specific forms are intentionally not guessed.
    return NormalizedDate(None, True, f"Unrecognized or ambiguous date {source!r}; value was not normalized.")
