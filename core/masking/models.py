"""Content-safe public types for the headless masking workflow.

These are contracts only: this module performs no detection or masking. Text and
matched values are held in slotted fields, omitted from representations and
public serialization, and validation errors are content-free.
"""

from __future__ import annotations

import secrets
from enum import StrEnum
from types import MappingProxyType
from collections.abc import Mapping
from typing import Iterable


def new_opaque_id() -> str:
    """Return a random identifier unrelated to source text or field values."""
    return secrets.token_urlsafe(24)


class SensitiveCategory(StrEnum):
    PERSONAL_NAME = "personal_name"
    COMPANY_NAME = "company_name"
    SUPPLIER_NAME = "supplier_name"
    IBAN = "iban"
    BANK_ACCOUNT = "bank_account"
    EMAIL = "email"
    PHONE = "phone"
    TAX_ID = "tax_id"
    POSTAL_ADDRESS = "postal_address"
    EMPLOYEE_ID = "employee_id"
    CUSTOMER_ID = "customer_id"
    USER_DEFINED = "user_defined"


class PseudonymNamespace(StrEnum):
    PERSON = "PERSON"
    COMPANY = "COMPANY"
    SUPPLIER = "SUPPLIER"
    CUSTOMER = "CUSTOMER"
    EMPLOYEE = "EMPLOYEE"
    ACCOUNT = "ACCOUNT"


class ReviewAction(StrEnum):
    ACCEPT = "accept"
    REMOVE = "remove"
    REJECT = "reject"
    EDIT = "edit"
    OVERRIDE_UNMASKED = "override_unmasked"
    SPLIT = "split"
    MERGE = "merge"


def _enum_value(enum_type: type[StrEnum], value: StrEnum | str) -> StrEnum:
    try:
        return enum_type(value)
    except (TypeError, ValueError):
        raise ValueError("Invalid categorical value.") from None


def _require_nonempty(value: str, message: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(message)
    return value


def _safe_repr(instance: object) -> str:
    public = instance.to_public_dict()  # type: ignore[attr-defined]
    fields = ", ".join(f"{key}={value!r}" for key, value in public.items())
    return f"{type(instance).__name__}({fields})"


class _SafePublicModel:
    __slots__ = ()

    def to_public_dict(self) -> dict[str, object]:
        """Return content-free metadata suitable for generic JSON encoding."""
        raise NotImplementedError

    def __repr__(self) -> str:
        return _safe_repr(self)

    def __str__(self) -> str:
        return _safe_repr(self)

    def __reduce_ex__(self, protocol: int) -> object:
        # These models deliberately cannot be pickled into persistent storage.
        raise TypeError("Masking models do not support generic object serialization.")


class DocumentField(_SafePublicModel):
    __slots__ = ("_field_id", "_text", "_row_index", "_field_name")

    def __init__(
        self,
        field_id: str,
        text: str,
        row_index: int | None = None,
        field_name: str | None = None,
    ) -> None:
        self._field_id = _require_nonempty(field_id, "Field path must be non-empty.")
        if not isinstance(text, str):
            raise TypeError("Field text must be a string.")
        if row_index is not None and (not isinstance(row_index, int) or row_index < 0):
            raise ValueError("Row index must be a non-negative integer.")
        if field_name is not None and not isinstance(field_name, str):
            raise TypeError("Field name must be a string or None.")
        self._text = text
        self._row_index = row_index
        self._field_name = field_name

    @property
    def field_id(self) -> str:
        return self._field_id

    @property
    def text(self) -> str:
        return self._text

    @property
    def row_index(self) -> int | None:
        return self._row_index

    @property
    def field_name(self) -> str | None:
        return self._field_name

    def to_public_dict(self) -> dict[str, object]:
        return {"row_index": self.row_index}


class DetectionItem(_SafePublicModel):
    __slots__ = (
        "_item_id", "_entity_id", "_category", "_field_id", "_start", "_end",
        "_match_text", "_field_length", "_suggested_token", "_method",
        "_validation_state", "_certainty", "_confidence", "_review_state",
    )

    def __init__(
        self,
        *,
        category: SensitiveCategory | str,
        field_id: str,
        start: int,
        end: int,
        match_text: str,
        field_length: int,
        suggested_token: str | None = None,
        method: str | None = None,
        validation_state: str = "unverified",
        certainty: str = "uncertain",
        confidence: float | None = None,
        review_state: str = "pending",
    ) -> None:
        if not isinstance(start, int) or not isinstance(end, int) or not isinstance(field_length, int):
            raise ValueError("Detection span is invalid.")
        if not isinstance(match_text, str) or start < 0 or end <= start or end > field_length:
            raise ValueError("Detection span is invalid.")
        if len(match_text) != end - start:
            raise ValueError("Detection span is invalid.")
        self._item_id = new_opaque_id()
        self._entity_id = new_opaque_id()
        self._category = _enum_value(SensitiveCategory, category)
        self._field_id = _require_nonempty(field_id, "Field path must be non-empty.")
        self._start = start
        self._end = end
        self._match_text = match_text
        self._field_length = field_length
        self._suggested_token = suggested_token
        self._method = method
        self._validation_state = validation_state
        self._certainty = certainty
        self._confidence = confidence
        self._review_state = review_state

    @property
    def item_id(self) -> str:
        return self._item_id

    @property
    def entity_id(self) -> str:
        return self._entity_id

    @property
    def category(self) -> SensitiveCategory:
        return self._category  # type: ignore[return-value]

    @property
    def field_id(self) -> str:
        return self._field_id

    @property
    def start(self) -> int:
        return self._start

    @property
    def end(self) -> int:
        return self._end

    @property
    def match_text(self) -> str:
        return self._match_text

    def to_public_dict(self) -> dict[str, object]:
        return {
            "item_id": self.item_id,
            "entity_id": self.entity_id,
            "category": self.category.value,
            "start": self.start,
            "end": self.end,
            "validation_state": self._validation_state,
            "certainty": self._certainty,
            "review_state": self._review_state,
        }


class ReviewDecision(_SafePublicModel):
    __slots__ = ("_target_id", "_action", "_replacement", "_related_entity_id")

    def __init__(
        self,
        target_id: str,
        action: ReviewAction | str,
        replacement: str | None = None,
        related_entity_id: str | None = None,
    ) -> None:
        self._target_id = _require_nonempty(target_id, "Decision target must be non-empty.")
        self._action = _enum_value(ReviewAction, action)
        if self._action is ReviewAction.EDIT and replacement is None:
            raise ValueError("Edit decisions require replacement text.")
        if self._action is not ReviewAction.EDIT and replacement is not None:
            raise ValueError("Replacement text is only valid for edit decisions.")
        if replacement is not None and not isinstance(replacement, str):
            raise TypeError("Replacement text must be a string.")
        if related_entity_id is not None and not isinstance(related_entity_id, str):
            raise TypeError("Related entity identifier must be a string or None.")
        self._replacement = replacement
        self._related_entity_id = related_entity_id

    @property
    def target_id(self) -> str:
        return self._target_id

    @property
    def action(self) -> ReviewAction:
        return self._action  # type: ignore[return-value]

    @property
    def replacement(self) -> str | None:
        return self._replacement

    @property
    def related_entity_id(self) -> str | None:
        return self._related_entity_id

    def to_public_dict(self) -> dict[str, object]:
        return {"action": self.action.value}


class CategoryBulkDecision(_SafePublicModel):
    __slots__ = ("_category", "_action")

    def __init__(self, category: SensitiveCategory | str, action: ReviewAction | str = ReviewAction.ACCEPT) -> None:
        self._category = _enum_value(SensitiveCategory, category)
        self._action = _enum_value(ReviewAction, action)
        if self._action is not ReviewAction.ACCEPT:
            raise ValueError("Category bulk decisions support accept only.")

    @property
    def category(self) -> SensitiveCategory:
        return self._category  # type: ignore[return-value]

    @property
    def action(self) -> ReviewAction:
        return self._action  # type: ignore[return-value]

    def to_public_dict(self) -> dict[str, object]:
        return {"category": self.category.value, "action": self.action.value}


class ReviewSession(_SafePublicModel):
    __slots__ = ("_session_id", "_fields", "_detections", "_decisions")

    def __init__(
        self,
        fields: Iterable[DocumentField],
        detections: Iterable[DetectionItem] = (),
        decisions: Iterable[ReviewDecision] = (),
    ) -> None:
        field_items = tuple(fields)
        detection_items = tuple(detections)
        decision_items = tuple(decisions)
        if any(not isinstance(item, DocumentField) for item in field_items):
            raise TypeError("Session fields must be DocumentField values.")
        if len({item.field_id for item in field_items}) != len(field_items):
            raise ValueError("Session field paths must be unique.")
        if any(not isinstance(item, DetectionItem) for item in detection_items):
            raise TypeError("Session detections must be DetectionItem values.")
        if any(not isinstance(item, ReviewDecision) for item in decision_items):
            raise TypeError("Session decisions must be ReviewDecision values.")
        self._session_id = new_opaque_id()
        self._fields = field_items
        self._detections = detection_items
        self._decisions = decision_items

    @property
    def session_id(self) -> str:
        return self._session_id

    @property
    def fields(self) -> tuple[DocumentField, ...]:
        return self._fields

    @property
    def detections(self) -> tuple[DetectionItem, ...]:
        return self._detections

    @property
    def decisions(self) -> tuple[ReviewDecision, ...]:
        return self._decisions

    def to_public_dict(self) -> dict[str, object]:
        return {
            "session_id": self.session_id,
            "field_count": len(self.fields),
            "detection_count": len(self.detections),
            "decision_count": len(self.decisions),
        }


class MaskingReport(_SafePublicModel):
    __slots__ = (
        "detections_validated", "candidates_uncertain", "entities_by_category",
        "accepted", "removed", "rejected", "edited", "unresolved",
        "override_unmasked", "rows_with_detections", "rows_with_accepted_replacement",
    )
    _COUNT_FIELDS = (
        "detections_validated", "candidates_uncertain", "accepted", "removed",
        "rejected", "edited", "unresolved", "override_unmasked",
        "rows_with_detections", "rows_with_accepted_replacement",
    )

    def __init__(
        self,
        *,
        entities_by_category: Mapping[SensitiveCategory | str, int] | None = None,
        **counts: int,
    ) -> None:
        allowed = set(self._COUNT_FIELDS)
        if set(counts) - allowed:
            raise ValueError("Unknown masking report count.")
        values = {name: counts.get(name, 0) for name in self._COUNT_FIELDS}
        for name, value in values.items():
            if not isinstance(value, int) or value < 0:
                raise ValueError("Masking report counts must be non-negative integers.")
            setattr(self, name, value)
        categories: dict[str, int] = {}
        for category, count in (entities_by_category or {}).items():
            category_name = _enum_value(SensitiveCategory, category).value
            if not isinstance(count, int) or count < 0:
                raise ValueError("Masking report counts must be non-negative integers.")
            categories[str(category_name)] = count
        self.entities_by_category = MappingProxyType(categories)

    def to_public_dict(self) -> dict[str, object]:
        return {
            **{name: getattr(self, name) for name in self._COUNT_FIELDS},
            "entities_by_category": dict(self.entities_by_category),
        }


class MaskedDocument(_SafePublicModel):
    __slots__ = ("_fields", "_report")

    def __init__(self, fields: Iterable[DocumentField], report: MaskingReport) -> None:
        field_items = tuple(fields)
        if any(not isinstance(item, DocumentField) for item in field_items):
            raise TypeError("Output fields must be DocumentField values.")
        if not isinstance(report, MaskingReport):
            raise TypeError("Output report must be a MaskingReport value.")
        self._fields = field_items
        self._report = report

    @property
    def fields(self) -> tuple[DocumentField, ...]:
        return self._fields

    @property
    def report(self) -> MaskingReport:
        return self._report

    def to_public_dict(self) -> dict[str, object]:
        return {"field_count": len(self.fields), "report": self.report.to_public_dict()}
