"""Public masking model contracts. All values here are synthetic test data."""

import json

import pytest

_INVALID_CATEGORY_MARKER = "synthetic exception marker"
_INVALID_SPAN_MARKER = "synthetic span marker"


def _exception_retains_marker(error, marker):
    pending = [error]
    seen = set()
    while pending:
        current = pending.pop()
        if current is None or id(current) in seen:
            continue
        seen.add(id(current))
        if marker in repr(current.args):
            return True
        pending.extend((current.__cause__, current.__context__))
        traceback = current.__traceback__
        while traceback is not None:
            for value in traceback.tb_frame.f_locals.values():
                if isinstance(value, str) and marker in value:
                    return True
                if isinstance(value, (tuple, list, set, frozenset)) and marker in repr(value):
                    return True
                if isinstance(value, dict) and marker in repr(value):
                    return True
            traceback = traceback.tb_next
    return False


def _models():
    from core.masking import models

    return models


def test_document_field_preserves_schema_path_and_hides_source_from_repr_and_str():
    models = _models()
    field = models.DocumentField("transactions[0].description", "synthetic private field")

    assert field.field_id == "transactions[0].description"
    assert field.text == "synthetic private field"
    assert "synthetic private field" not in repr(field)
    assert "synthetic private field" not in str(field)


def test_field_path_validation_error_does_not_echo_source_text():
    models = _models()

    with pytest.raises(ValueError) as error:
        models.DocumentField("", "synthetic private field")

    assert "synthetic private field" not in str(error.value)


def test_invalid_category_does_not_retain_content_in_exception_chain():
    models = _models()

    with pytest.raises(ValueError) as error:
        models.DetectionItem(
            category=_INVALID_CATEGORY_MARKER,
            field_id="transactions[0].description",
            start=0,
            end=1,
            match_text="x",
            field_length=1,
        )

    if _exception_retains_marker(error.value, _INVALID_CATEGORY_MARKER):
        pytest.fail("Exception chain or traceback retained a sensitive input value.", pytrace=False)


def test_invalid_span_does_not_retain_match_in_exception_chain_or_traceback():
    models = _models()

    with pytest.raises(ValueError) as error:
        models.DetectionItem(
            category=models.SensitiveCategory.EMAIL,
            field_id="transactions[0].description",
            start=0,
            end=2,
            match_text=_INVALID_SPAN_MARKER,
            field_length=2,
        )

    if _exception_retains_marker(error.value, _INVALID_SPAN_MARKER):
        pytest.fail("Exception chain or traceback retained a matched value.", pytrace=False)


def test_session_and_detection_ids_are_opaque_random_and_content_independent():
    models = _models()
    first_field = models.DocumentField("statement.memo", "synthetic private field")
    second_field = models.DocumentField("statement.memo", "synthetic private field")
    first = models.ReviewSession(fields=(first_field,))
    second = models.ReviewSession(fields=(second_field,))
    first_item = models.DetectionItem(
        category=models.SensitiveCategory.EMAIL,
        field_id=first_field.field_id,
        start=0,
        end=9,
        match_text="synthetic",
        field_length=len(first_field.text),
    )
    second_item = models.DetectionItem(
        category=models.SensitiveCategory.EMAIL,
        field_id=second_field.field_id,
        start=0,
        end=9,
        match_text="synthetic",
        field_length=len(second_field.text),
    )

    assert first.session_id != second.session_id
    assert first_item.item_id != second_item.item_id
    assert first_item.entity_id != second_item.entity_id
    for opaque_id in (first.session_id, first_item.item_id, first_item.entity_id):
        assert "synthetic private field" not in opaque_id
        assert "synthetic" not in opaque_id


def test_categories_and_namespaces_match_the_approved_public_sets():
    models = _models()

    assert {item.value for item in models.SensitiveCategory} == {
        "personal_name",
        "company_name",
        "supplier_name",
        "iban",
        "bank_account",
        "email",
        "phone",
        "tax_id",
        "postal_address",
        "employee_id",
        "customer_id",
        "user_defined",
    }
    assert {item.value for item in models.PseudonymNamespace} == {
        "PERSON",
        "COMPANY",
        "SUPPLIER",
        "CUSTOMER",
        "EMPLOYEE",
        "ACCOUNT",
    }


@pytest.mark.parametrize(
    "start,end,field_length,match_text",
    [(-1, 2, 8, "abc"), (3, 3, 8, ""), (2, 9, 8, "1234567"), (1, 4, 8, "xy")],
)
def test_invalid_detection_spans_are_rejected_without_echoing_match(start, end, field_length, match_text):
    models = _models()

    with pytest.raises(ValueError) as error:
        models.DetectionItem(
            category=models.SensitiveCategory.EMAIL,
            field_id="transactions[0].description",
            start=start,
            end=end,
            match_text=match_text,
            field_length=field_length,
        )

    assert str(error.value) == "Detection span is invalid."


def test_valid_detection_span_keeps_match_text_out_of_repr_and_str():
    models = _models()
    item = models.DetectionItem(
        category=models.SensitiveCategory.EMAIL,
        field_id="transactions[0].description",
        start=2,
        end=7,
        match_text="match",
        field_length=10,
    )

    assert item.start == 2
    assert item.end == 7
    assert item.match_text == "match"
    assert "match" not in repr(item)
    assert "match" not in str(item)


def test_sensitive_models_have_safe_explicit_and_generic_json_serialization():
    models = _models()
    field = models.DocumentField("statement.memo", "synthetic private field")
    item = models.DetectionItem(
        category=models.SensitiveCategory.EMAIL,
        field_id=field.field_id,
        start=0,
        end=5,
        match_text="match",
        field_length=len(field.text),
    )
    decision = models.ReviewDecision(
        target_id=item.item_id,
        action=models.ReviewAction.EDIT,
        replacement="synthetic replacement text",
    )
    session = models.ReviewSession(fields=(field,), detections=(item,), decisions=(decision,))
    output = models.MaskedDocument(fields=(field,), report=models.MaskingReport())

    for value in (field, item, decision, session, output):
        assert "synthetic private field" not in repr(value)
        assert "synthetic private field" not in str(value)
        assert "match" not in repr(value)
        assert "match" not in str(value)
        assert "synthetic replacement text" not in repr(value)
        assert "synthetic replacement text" not in str(value)

    encoded = json.dumps(
        {"field": field, "detection": item, "session": session, "output": output},
        default=lambda value: value.to_public_dict(),
    )
    assert "synthetic private field" not in encoded
    assert "match" not in encoded
    assert "synthetic replacement text" not in encoded

    with pytest.raises(TypeError) as error:
        json.dumps(field, default=vars)
    assert "synthetic private field" not in str(error.value)


def test_review_decision_bulk_decision_and_output_types_are_constructible():
    models = _models()
    decision = models.ReviewDecision(target_id="opaque-item", action=models.ReviewAction.ACCEPT)
    bulk = models.CategoryBulkDecision(category=models.SensitiveCategory.EMAIL)
    report = models.MaskingReport()
    output = models.MaskedDocument(fields=(), report=report)

    assert decision.action is models.ReviewAction.ACCEPT
    assert bulk.action is models.ReviewAction.ACCEPT
    assert output.report is report
