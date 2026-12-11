import uuid
from datetime import UTC, datetime, timedelta

import httpx
import pytest
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from documind.documents.models import Document, DocumentType

pytestmark = pytest.mark.anyio

BASE_URL = "/api/v1/documents"


async def _create(client: httpx.AsyncClient, **overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {"title": "Labour Code", "doc_type": "law"} | overrides
    response = await client.post(BASE_URL, json=payload)
    assert response.status_code == 201, response.text
    body: dict[str, object] = response.json()
    return body


async def _seed(
    factory: async_sessionmaker[AsyncSession], title: str, created_at: datetime
) -> uuid.UUID:
    async with factory() as session:
        document = Document(
            title=title,
            doc_type=DocumentType.OTHER,
            created_at=created_at,
            updated_at=created_at,
        )
        session.add(document)
        await session.commit()
        return document.id


async def test_create_returns_201_with_location_and_server_defaults(
    api_client: httpx.AsyncClient,
) -> None:
    response = await api_client.post(
        BASE_URL,
        json={"title": "  Decree 13  ", "doc_type": "decree", "issued_date": "2023-04-17"},
    )

    assert response.status_code == 201
    body = response.json()
    assert response.headers["location"] == f"http://testserver{BASE_URL}/{body['id']}"
    assert body["title"] == "Decree 13"
    assert body["doc_type"] == "decree"
    assert body["issued_date"] == "2023-04-17"
    assert body["status"] == "pending"
    assert body["source_format"] is None
    assert body["created_at"] is not None
    assert body["updated_at"] is not None
    assert "deleted_at" not in body


async def test_get_returns_created_document(api_client: httpx.AsyncClient) -> None:
    created = await _create(api_client)

    response = await api_client.get(f"{BASE_URL}/{created['id']}")

    assert response.status_code == 200
    assert response.json() == created


async def test_get_unknown_document_returns_404(api_client: httpx.AsyncClient) -> None:
    response = await api_client.get(f"{BASE_URL}/{uuid.uuid4()}")

    assert response.status_code == 404
    assert "was not found" in response.json()["detail"]


async def test_invalid_document_id_returns_422(api_client: httpx.AsyncClient) -> None:
    response = await api_client.get(f"{BASE_URL}/not-a-uuid")

    assert response.status_code == 422


@pytest.mark.parametrize(
    "payload",
    [
        {"doc_type": "law"},
        {"title": "   ", "doc_type": "law"},
        {"title": "x" * 501, "doc_type": "law"},
        {"title": "Code", "doc_type": "novel"},
        {"title": "Code", "doc_type": "law", "status": "done"},
        {"title": "a\u0000b", "doc_type": "law"},
        {"title": "Code", "doc_type": "law", "issued_date": 0},
    ],
)
async def test_create_rejects_invalid_payload(
    api_client: httpx.AsyncClient, payload: dict[str, object]
) -> None:
    response = await api_client.post(BASE_URL, json=payload)

    assert response.status_code == 422


async def test_list_returns_newest_first_and_honours_limit(
    api_client: httpx.AsyncClient, db_session_factory: async_sessionmaker[AsyncSession]
) -> None:
    start = datetime(2026, 1, 1, tzinfo=UTC)
    for day in range(3):
        await _seed(db_session_factory, f"Document {day}", start + timedelta(days=day))

    response = await api_client.get(BASE_URL, params={"limit": 2})

    assert response.status_code == 200
    assert [item["title"] for item in response.json()] == ["Document 2", "Document 1"]


async def test_list_breaks_created_at_ties_by_id_descending(
    api_client: httpx.AsyncClient, db_session_factory: async_sessionmaker[AsyncSession]
) -> None:
    moment = datetime(2026, 1, 1, tzinfo=UTC)
    ids = [await _seed(db_session_factory, f"Tie {n}", moment) for n in range(3)]

    response = await api_client.get(BASE_URL)

    assert [item["id"] for item in response.json()] == [
        str(document_id) for document_id in sorted(ids, reverse=True)
    ]


@pytest.mark.parametrize("limit", [0, 101])
async def test_list_rejects_out_of_range_limit(api_client: httpx.AsyncClient, limit: int) -> None:
    response = await api_client.get(BASE_URL, params={"limit": limit})

    assert response.status_code == 422


async def test_patch_updates_only_given_fields_and_bumps_updated_at(
    api_client: httpx.AsyncClient, db_session_factory: async_sessionmaker[AsyncSession]
) -> None:
    old = datetime(2020, 1, 1, tzinfo=UTC)
    document_id = await _seed(db_session_factory, "Old title", old)

    response = await api_client.patch(f"{BASE_URL}/{document_id}", json={"title": "New title"})

    assert response.status_code == 200
    body = response.json()
    assert body["title"] == "New title"
    assert body["doc_type"] == "other"
    assert datetime.fromisoformat(body["created_at"]) == old
    assert datetime.fromisoformat(body["updated_at"]) > old
    assert (await api_client.get(f"{BASE_URL}/{document_id}")).json() == body


async def test_patch_can_clear_issued_date(api_client: httpx.AsyncClient) -> None:
    created = await _create(api_client, issued_date="2024-01-01")

    response = await api_client.patch(f"{BASE_URL}/{created['id']}", json={"issued_date": None})

    assert response.status_code == 200
    assert response.json()["issued_date"] is None
    stored = await api_client.get(f"{BASE_URL}/{created['id']}")
    assert stored.json()["issued_date"] is None


@pytest.mark.parametrize(
    ("payload", "field"),
    [
        ({"title": None}, "title"),
        ({"doc_type": None}, "doc_type"),
        ({"title": "a\u0000b"}, "title"),
        ({"status": "done"}, "status"),
    ],
)
async def test_patch_rejects_invalid_payload(
    api_client: httpx.AsyncClient, payload: dict[str, object], field: str
) -> None:
    created = await _create(api_client)

    response = await api_client.patch(f"{BASE_URL}/{created['id']}", json=payload)

    assert response.status_code == 422
    assert response.json()["detail"][0]["loc"][:2] == ["body", field]
    assert (await api_client.get(f"{BASE_URL}/{created['id']}")).json() == created


async def test_patch_unknown_document_returns_404(api_client: httpx.AsyncClient) -> None:
    response = await api_client.patch(f"{BASE_URL}/{uuid.uuid4()}", json={"title": "X"})

    assert response.status_code == 404


async def test_delete_soft_deletes_document(
    api_client: httpx.AsyncClient, db_session_factory: async_sessionmaker[AsyncSession]
) -> None:
    created = await _create(api_client)
    document_url = f"{BASE_URL}/{created['id']}"

    response = await api_client.delete(document_url)

    assert response.status_code == 204
    assert response.content == b""
    assert (await api_client.get(document_url)).status_code == 404
    assert (await api_client.patch(document_url, json={"title": "X"})).status_code == 404
    assert (await api_client.delete(document_url)).status_code == 404
    assert created["id"] not in [item["id"] for item in (await api_client.get(BASE_URL)).json()]

    async with db_session_factory() as session:
        stored = await session.get(Document, uuid.UUID(str(created["id"])))
    assert stored is not None
    assert stored.deleted_at is not None


async def test_openapi_documents_endpoints_and_responses(api_client: httpx.AsyncClient) -> None:
    schema = (await api_client.get("/openapi.json")).json()
    paths = schema["paths"]
    item_path = f"{BASE_URL}/{{document_id}}"

    assert set(paths[BASE_URL]) == {"get", "post"}
    assert set(paths[item_path]) == {"get", "patch", "delete"}
    assert "Location" in paths[BASE_URL]["post"]["responses"]["201"]["headers"]
    for method in ("get", "patch", "delete"):
        not_found = paths[item_path][method]["responses"]["404"]
        assert not_found["content"]["application/json"]["schema"] == {
            "$ref": "#/components/schemas/ErrorResponse"
        }
