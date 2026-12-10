from __future__ import annotations

from tests.helpers import auth_headers, register_user

PASSWORD = "correct horse battery"


def test_register_login_and_me(client) -> None:
    response = client.post(
        "/api/v1/auth/register",
        json={"email": "Alice@Example.com", "password": PASSWORD},
    )
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["token_type"] == "bearer"
    assert body["user"]["email"] == "alice@example.com"
    token = body["access_token"]

    me = client.get("/api/v1/auth/me", headers=auth_headers(token))
    assert me.status_code == 200
    assert me.json()["email"] == "alice@example.com"

    wrong = client.post(
        "/api/v1/auth/login",
        json={"email": "alice@example.com", "password": "wrong password"},
    )
    assert wrong.status_code == 401
    assert wrong.json()["detail"] == "Incorrect email or password."

    login = client.post(
        "/api/v1/auth/login",
        json={"email": "ALICE@example.com", "password": PASSWORD},
    )
    assert login.status_code == 200
    assert login.json()["access_token"]


def test_duplicate_registration_is_rejected(client) -> None:
    register_user(client)
    response = client.post(
        "/api/v1/auth/register",
        json={"email": "alice@example.com", "password": PASSWORD},
    )
    assert response.status_code == 409


def test_registration_validation(client) -> None:
    short_password = client.post(
        "/api/v1/auth/register", json={"email": "a@example.com", "password": "short"}
    )
    assert short_password.status_code == 422
    bad_email = client.post(
        "/api/v1/auth/register", json={"email": "not-an-email", "password": PASSWORD}
    )
    assert bad_email.status_code == 422


def test_protected_routes_require_a_token(client) -> None:
    for method, path in [
        ("get", "/api/v1/documents"),
        ("get", "/api/v1/collections"),
        ("get", "/api/v1/auth/me"),
    ]:
        response = getattr(client, method)(path)
        assert response.status_code == 401, path
    response = client.post("/api/v1/search", json={"query": "anything"})
    assert response.status_code == 401


def test_invalid_token_is_rejected(client) -> None:
    response = client.get(
        "/api/v1/auth/me", headers={"Authorization": "Bearer not-a-token"}
    )
    assert response.status_code == 401
