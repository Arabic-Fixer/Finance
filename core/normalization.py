"""Value-preserving date and amount normalization."""
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
import re
import unicodedata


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


@dataclass(frozen=True)
class LedgerAmount:
    amount: Decimal | None
    direction: str | None
    uncertain: bool
    warning: str | None = None


_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "01234567890123456789")
_ARABIC_MINUS = "−"
_ARABIC_DECIMAL = "٫"
_ARABIC_GROUP = "٬"


def _uncertain_amount(source: str, reason: str) -> NormalizedAmount:
    return NormalizedAmount(
        value=None,
        uncertain=True,
        warning=f"Ambiguous amount {source!r}: {reason}; value was not normalized.",
    )


def normalize_amount(source: str, *, locale: str | None = None) -> Decimal | NormalizedAmount:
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

    if locale == "european":
        return _normalize_european_amount(source, value, sign, negative_parentheses)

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


def _normalize_european_amount(source: str, value: str, sign: str, negative_parentheses: bool) -> Decimal | NormalizedAmount:
    """Parse under a document-proven comma-decimal, dot-grouping convention."""
    if negative_parentheses and sign:
        return _uncertain_amount(source, "multiple sign conventions")
    if negative_parentheses:
        sign = "-"
    if "," in value:
        if value.count(",") != 1:
            return _uncertain_amount(source, "invalid European decimal separator")
        integer, fractional = value.split(",")
        if len(fractional) != 2 or not fractional.isdigit():
            return _uncertain_amount(source, "European decimal amounts require two fractional digits")
        if "." in integer:
            groups = integer.split(".")
            if not (1 <= len(groups[0]) <= 3 and all(len(group) == 3 for group in groups[1:])):
                return _uncertain_amount(source, "invalid European thousands grouping")
            integer = "".join(groups)
        if not integer.isdigit():
            return _uncertain_amount(source, "invalid European amount")
        normalized = f"{integer}.{fractional}"
    elif "." in value:
        groups = value.split(".")
        if not (1 <= len(groups[0]) <= 3 and all(len(group) == 3 for group in groups[1:])):
            return _uncertain_amount(source, "invalid European thousands grouping")
        normalized = "".join(groups)
    else:
        normalized = value
    try:
        return Decimal(sign + normalized)
    except Exception:
        return _uncertain_amount(source, "invalid European decimal amount")


def parse_ledger_amount(source: str, *, locale: str | None = None) -> LedgerAmount:
    """Parse a signed European ledger amount with a trailing D/C marker."""
    match = re.fullmatch(r"\s*(.*?)\s*([dDcC])\s*", str(source))
    if not match or not match.group(1).strip():
        return LedgerAmount(None, None, True, f"Uncertain ledger amount {source!r}: missing trailing D/C direction marker.")
    magnitude_text, direction = match.group(1).strip(), match.group(2).upper()
    parsed = normalize_amount(magnitude_text, locale=locale)
    if isinstance(parsed, NormalizedAmount):
        return LedgerAmount(None, direction, True, parsed.warning)
    if parsed < 0:
        return LedgerAmount(None, direction, True, f"Uncertain ledger amount {source!r}: amount sign conflicts with D/C direction marker.")
    signed = -parsed if direction == "D" else parsed
    return LedgerAmount(signed, direction, False, None)


_GREEK_CONFUSABLES = str.maketrans({
    "α": "a", "β": "b", "ε": "e", "ι": "i", "κ": "k", "ο": "o",
    "ρ": "p", "τ": "t", "υ": "y", "χ": "x", "ν": "v",
    "Α": "a", "Β": "b", "Ε": "e", "Ι": "i", "Κ": "k", "Ο": "o",
    "Ρ": "p", "Τ": "t", "Υ": "y", "Χ": "x", "Ν": "v",
})

_ARABIC_KEY_VARIANTS = str.maketrans({
    "أ": "ا", "إ": "ا", "آ": "ا", "ٱ": "ا", "ى": "ي", "ؤ": "و", "ئ": "ي", "ـ": "",
})
_ARABIC_DIACRITICS = re.compile(r"[\u064b-\u065f\u0670\u06d6-\u06ed]")


def normalized_match_key(text: str) -> str:
    """Create a comparison key while leaving source text untouched elsewhere."""
    normalized = unicodedata.normalize("NFKC", str(text)).casefold().translate(_GREEK_CONFUSABLES)
    normalized = _ARABIC_DIACRITICS.sub("", normalized).translate(_ARABIC_KEY_VARIANTS)
    return " ".join(normalized.split())


def normalize_date(source: str, *, day_first: bool | None = None) -> date | NormalizedDate:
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
        if first <= 12 and second <= 12 and day_first is None:
            return NormalizedDate(None, True, f"Ambiguous date {source!r}: day/month order is unclear.")
        if day_first is True or (first > 12 and second <= 12):
            day, month = first, second
        elif day_first is False or (second > 12 and first <= 12):
            month, day = first, second
        else:
            return NormalizedDate(None, True, f"Invalid or ambiguous date {source!r}.")
        try:
            return date(year, month, day)
        except ValueError:
            return NormalizedDate(None, True, f"Invalid calendar date {source!r}.")

    # Month names and other locale-specific forms are intentionally not guessed.
    return NormalizedDate(None, True, f"Unrecognized or ambiguous date {source!r}; value was not normalized.")
