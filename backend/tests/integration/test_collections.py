from __future__ import annotations

from tests.helpers import auth_headers, make_pdf, register_user, upload_pdf


def test_collection_lifecycle(client) -> None:
    headers = auth_headers(register_user(client)["access_token"])
    created = client.post(
        "/api/v1/collections",
        headers=headers,
        json={"name": "Transformer papers", "description": "Reading list"},
    )
    assert created.status_code == 201, created.text
    collection = created.json()
    assert collection["name"] == "Transformer papers"
    assert collection["document_count"] == 0

    document = upload_pdf(
        client, headers, make_pdf(["Attention is all you need. Transformers rely on self attention."]),
        filename="attention.pdf",
    ).json()

    added = client.post(
        f"/api/v1/collections/{collection['id']}/documents",
        headers=headers,
        json={"document_ids": [document["id"]]},
    )
    assert added.status_code == 200
    assert added.json()["document_count"] == 1
    assert added.json()["documents"][0]["title"] == "Attention"

    listing = client.get("/api/v1/collections", headers=headers).json()
    assert len(listing) == 1
    assert listing[0]["document_count"] == 1

    renamed = client.patch(
        f"/api/v1/collections/{collection['id']}",
        headers=headers,
        json={"name": "Updated name"},
    )
    assert renamed.status_code == 200
    assert renamed.json()["name"] == "Updated name"

    removed = client.delete(
        f"/api/v1/collections/{collection['id']}/documents/{document['id']}",
        headers=headers,
    )
    assert removed.status_code == 204
    detail = client.get(
        f"/api/v1/collections/{collection['id']}", headers=headers
    ).json()
    assert detail["document_count"] == 0

    deleted = client.delete(
        f"/api/v1/collections/{collection['id']}", headers=headers
    )
    assert deleted.status_code == 204
    assert client.get(
        f"/api/v1/collections/{collection['id']}", headers=headers
    ).status_code == 404


def test_collection_validation(client) -> None:
    headers = auth_headers(register_user(client)["access_token"])
    blank = client.post("/api/v1/collections", headers=headers, json={"name": "   "})
    assert blank.status_code == 422
    missing = client.post(
        "/api/v1/collections", headers=headers, json={"name": "x"}
    )
    assert missing.status_code == 201
    not_found = client.get(
        "/api/v1/collections/00000000-0000-0000-0000-000000000000", headers=headers
    )
    assert not_found.status_code == 404
