from __future__ import annotations

from tests.helpers import auth_headers, make_pdf, register_user, upload_pdf


def _user(client, email: str) -> dict[str, str]:
    return auth_headers(register_user(client, email=email)["access_token"])


def test_documents_are_private_to_their_owner(client) -> None:
    alice = _user(client, "alice@example.com")
    bob = _user(client, "bob@example.com")
    document = upload_pdf(
        client, alice, make_pdf(["Alice private notes about retrieval methods."]), filename="alice.pdf"
    ).json()

    for path in [
        f"/api/v1/documents/{document['id']}",
        f"/api/v1/documents/{document['id']}/pages",
        f"/api/v1/documents/{document['id']}/file",
    ]:
        assert client.get(path, headers=bob).status_code == 404, path

    assert client.delete(
        f"/api/v1/documents/{document['id']}", headers=bob
    ).status_code == 404
    assert client.post(
        f"/api/v1/documents/{document['id']}/reprocess", headers=bob
    ).status_code == 404
    assert client.get("/api/v1/documents", headers=bob).json()["total"] == 0

    # Bob cannot force a search over Alice's document id.
    scoped = client.post(
        "/api/v1/search",
        headers=bob,
        json={"query": "retrieval methods", "document_ids": [document["id"]]},
    )
    assert scoped.status_code == 404

    workspace = client.post(
        "/api/v1/search",
        headers=bob,
        json={"query": "retrieval methods"},
    )
    assert workspace.status_code == 200
    assert workspace.json()["results"] == []
    assert workspace.json()["documents_searched"] == 0


def test_collections_are_private_to_their_owner(client) -> None:
    alice = _user(client, "alice@example.com")
    bob = _user(client, "bob@example.com")
    collection = client.post(
        "/api/v1/collections", headers=alice, json={"name": "Alice papers"}
    ).json()

    assert client.get(
        f"/api/v1/collections/{collection['id']}", headers=bob
    ).status_code == 404
    assert client.get("/api/v1/collections", headers=bob).json() == []

    alice_document = upload_pdf(
        client, alice, make_pdf(["Alice's private paper text."]), filename="a.pdf"
    ).json()
    add_foreign_document = client.post(
        f"/api/v1/collections/{collection['id']}/documents",
        headers=bob,
        json={"document_ids": [alice_document["id"]]},
    )
    assert add_foreign_document.status_code == 404

    bob_collection = client.post(
        "/api/v1/collections", headers=bob, json={"name": "Bob papers"}
    ).json()
    cross_add = client.post(
        f"/api/v1/collections/{bob_collection['id']}/documents",
        headers=bob,
        json={"document_ids": [alice_document["id"]]},
    )
    assert cross_add.status_code == 404


def test_collection_search_only_uses_collection_documents(client) -> None:
    headers = _user(client, "carol@example.com")
    ml = upload_pdf(
        client,
        headers,
        make_pdf(["Neural network training uses gradient descent to minimize loss."]),
        filename="ml.pdf",
    ).json()
    upload_pdf(
        client,
        headers,
        make_pdf(["Database indexes accelerate SQL query execution."]),
        filename="db.pdf",
    )
    collection = client.post(
        "/api/v1/collections", headers=headers, json={"name": "ML course"}
    ).json()
    added = client.post(
        f"/api/v1/collections/{collection['id']}/documents",
        headers=headers,
        json={"document_ids": [ml["id"]]},
    )
    assert added.status_code == 200
    assert added.json()["document_count"] == 1

    response = client.post(
        "/api/v1/search",
        headers=headers,
        json={"query": "gradient descent neural network", "collection_id": collection["id"]},
    )
    assert response.status_code == 200
    assert response.json()["scope"] == "collection"
    assert response.json()["documents_searched"] == 1
    assert all(result["document_id"] == ml["id"] for result in response.json()["results"])
