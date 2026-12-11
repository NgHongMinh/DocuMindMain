import pytest
from pydantic import ValidationError

from documind.documents.models import DocumentType
from documind.documents.schemas import DocumentCreate, DocumentUpdate


def test_create_strips_title_and_defaults_issued_date() -> None:
    data = DocumentCreate.model_validate({"title": "  Labour Code ", "doc_type": "law"})

    assert data.title == "Labour Code"
    assert data.doc_type is DocumentType.LAW
    assert data.issued_date is None


@pytest.mark.parametrize(
    "payload",
    [
        {"doc_type": "law"},
        {"title": "", "doc_type": "law"},
        {"title": "   ", "doc_type": "law"},
        {"title": "x" * 501, "doc_type": "law"},
        {"title": "Code", "doc_type": "unknown"},
        {"title": "Code", "doc_type": "law", "status": "done"},
        {"title": "Code", "doc_type": "law", "source_format": "pdf"},
        {"title": "a\x00b", "doc_type": "law"},
        {"title": "Code", "doc_type": "law", "issued_date": 0},
        {"title": "Code", "doc_type": "law", "issued_date": 1700000000.5},
        {"title": "Code", "doc_type": "law", "issued_date": "2024-02-30"},
    ],
)
def test_create_rejects_invalid_payload(payload: dict[str, object]) -> None:
    with pytest.raises(ValidationError):
        DocumentCreate.model_validate(payload)


def test_create_accepts_title_at_max_length() -> None:
    data = DocumentCreate.model_validate({"title": "x" * 500, "doc_type": "other"})

    assert len(data.title) == 500


def test_update_keeps_track_of_provided_fields_only() -> None:
    data = DocumentUpdate.model_validate({"title": "New"})

    assert data.model_dump(exclude_unset=True) == {"title": "New"}


def test_update_allows_clearing_issued_date() -> None:
    data = DocumentUpdate.model_validate({"issued_date": None})

    assert data.model_dump(exclude_unset=True) == {"issued_date": None}


@pytest.mark.parametrize("field", ["title", "doc_type"])
def test_update_rejects_null_for_required_fields(field: str) -> None:
    with pytest.raises(ValidationError, match="cannot be null") as exc_info:
        DocumentUpdate.model_validate({field: None})

    assert exc_info.value.errors()[0]["loc"] == (field,)


def test_update_schema_does_not_advertise_null_for_required_fields() -> None:
    properties = DocumentUpdate.model_json_schema()["properties"]

    assert "anyOf" not in properties["title"]
    assert "anyOf" not in properties["doc_type"]
    assert {"type": "null"} in properties["issued_date"]["anyOf"]


@pytest.mark.parametrize(
    "payload", [{"title": " "}, {"title": "\x00"}, {"status": "done"}, {"issued_date": 0}]
)
def test_update_rejects_invalid_payload(payload: dict[str, object]) -> None:
    with pytest.raises(ValidationError):
        DocumentUpdate.model_validate(payload)
