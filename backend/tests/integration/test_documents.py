from __future__ import annotations

import pytest
from sqlalchemy import func, select

from app.core.config import get_settings
from app.models.chunk import DocumentChunk
from app.models.document import Document
from tests.helpers import auth_headers, make_pdf, register_user, upload_pdf

SAMPLE_PAGES = [
    ("Retrieval augmented generation combines a retriever with a language model. "
     "The retriever selects passages from a private document collection."),
    ("An answer should cite the document and page that support each claim. "
     "If no relevant passage is found the assistant should decline to answer."),
]


def _alice(client) -> dict[str, str]:
    body = register_user(client)
    return auth_headers(body["access_token"])


def test_upload_extracts_chunks_and_pages(client, db_session) -> None:
    headers = _alice(client)
    data = make_pdf(SAMPLE_PAGES, title="RAG Study", toc=[[1, "Introduction", 1]])
    response = upload_pdf(client, headers, data, filename="rag-study.pdf")
    assert response.status_code == 201, response.text
    document = response.json()
    assert document["processing_status"] == "ready"
    assert document["processing_error"] is None
    assert document["page_count"] == 2
    assert document["title"] == "Rag Study"
    assert document["original_filename"] == "rag-study.pdf"

    chunk_count = db_session.scalar(
        select(func.count()).select_from(DocumentChunk).where(
            DocumentChunk.document_id == document["id"]
        )
    )
    assert chunk_count and chunk_count > 0

    pages = client.get(
        f"/api/v1/documents/{document['id']}/pages", headers=headers
    )
    assert pages.status_code == 200
    body = pages.json()
    assert len(body["pages"]) == 2
    assert "Retrieval augmented generation" in body["pages"][0]["text"]

    download = client.get(
        f"/api/v1/documents/{document['id']}/file", headers=headers
    )
    assert download.status_code == 200
    assert download.headers["content-type"] == "application/pdf"
    assert download.content.startswith(b"%PDF-")


def test_scanned_pdf_is_marked_failed_with_explanation(client) -> None:
    headers = _alice(client)
    response = upload_pdf(client, headers, make_pdf(["", ""]), filename="scan.pdf")
    assert response.status_code == 201
    document = response.json()
    assert document["processing_status"] == "failed"
    assert "scanned" in document["processing_error"].lower()
    assert "ocr" in document["processing_error"].lower()


def test_invalid_uploads_are_rejected(client) -> None:
    headers = _alice(client)
    wrong_extension = upload_pdf(
        client, headers, make_pdf(["Some text here for extraction."]), filename="notes.txt"
    )
    assert wrong_extension.status_code == 415

    fake_pdf = upload_pdf(client, headers, b"this is not a pdf", filename="fake.pdf")
    assert fake_pdf.status_code == 422

    wrong_mime = upload_pdf(
        client,
        headers,
        make_pdf(["Some text here for extraction."]),
        filename="paper.pdf",
        content_type="text/plain",
    )
    assert wrong_mime.status_code == 415

    no_file = client.post("/api/v1/documents", headers=headers)
    assert no_file.status_code == 422


def test_custom_title_is_used(client) -> None:
    headers = _alice(client)
    response = upload_pdf(
        client, headers, make_pdf(SAMPLE_PAGES), filename="x.pdf", title="My Paper"
    )
    assert response.status_code == 201
    assert response.json()["title"] == "My Paper"


def test_list_search_and_filter_documents(client) -> None:
    headers = _alice(client)
    upload_pdf(client, headers, make_pdf(SAMPLE_PAGES), filename="attention.pdf")
    upload_pdf(client, headers, make_pdf(["", ""]), filename="broken-scan.pdf")

    all_documents = client.get("/api/v1/documents", headers=headers).json()
    assert all_documents["total"] == 2

    filtered = client.get(
        "/api/v1/documents", headers=headers, params={"q": "attention"}
    ).json()
    assert filtered["total"] == 1
    assert filtered["items"][0]["original_filename"] == "attention.pdf"

    ready = client.get(
        "/api/v1/documents", headers=headers, params={"status": "ready"}
    ).json()
    assert ready["total"] == 1
    failed = client.get(
        "/api/v1/documents", headers=headers, params={"status": "failed"}
    ).json()
    assert failed["total"] == 1


def test_rename_document(client) -> None:
    headers = _alice(client)
    created = upload_pdf(client, headers, make_pdf(SAMPLE_PAGES), filename="a.pdf").json()
    response = client.patch(
        f"/api/v1/documents/{created['id']}",
        headers=headers,
        json={"title": "Renamed paper"},
    )
    assert response.status_code == 200
    assert response.json()["title"] == "Renamed paper"


def test_delete_removes_file_chunks_and_metadata(client, db_session, tmp_path) -> None:
    headers = _alice(client)
    created = upload_pdf(client, headers, make_pdf(SAMPLE_PAGES), filename="delete-me.pdf").json()
    settings = get_settings()
    stored_files = list(settings.storage_dir.rglob("source.pdf"))
    assert len(stored_files) == 1

    response = client.delete(f"/api/v1/documents/{created['id']}", headers=headers)
    assert response.status_code == 204
    assert not stored_files[0].exists()
    assert db_session.scalar(
        select(func.count()).select_from(DocumentChunk).where(
            DocumentChunk.document_id == created["id"]
        )
    ) == 0
    assert db_session.scalar(
        select(func.count()).select_from(Document).where(Document.id == created["id"])
    ) == 0
    assert client.get(f"/api/v1/documents/{created['id']}", headers=headers).status_code == 404


def test_reprocess_rebuilds_chunks(client, db_session) -> None:
    headers = _alice(client)
    created = upload_pdf(client, headers, make_pdf(SAMPLE_PAGES), filename="reprocess.pdf").json()
    first_count = db_session.scalar(
        select(func.count()).select_from(DocumentChunk).where(
            DocumentChunk.document_id == created["id"]
        )
    )
    response = client.post(
        f"/api/v1/documents/{created['id']}/reprocess", headers=headers
    )
    assert response.status_code == 200
    assert response.json()["processing_status"] == "ready"
    db_session.expire_all()
    second_count = db_session.scalar(
        select(func.count()).select_from(DocumentChunk).where(
            DocumentChunk.document_id == created["id"]
        )
    )
    assert first_count == second_count


def test_pagination(client) -> None:
    headers = _alice(client)
    for index in range(3):
        upload_pdf(client, headers, make_pdf(SAMPLE_PAGES), filename=f"paper-{index}.pdf")
    page = client.get(
        "/api/v1/documents",
        headers=headers,
        params={"limit": 2, "offset": 2},
    ).json()
    assert page["total"] == 3
    assert len(page["items"]) == 1

    invalid = client.get(
        "/api/v1/documents", headers=headers, params={"limit": 1000}
    )
    assert invalid.status_code == 422
