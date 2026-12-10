from __future__ import annotations

import io

import pymupdf


def make_pdf(
    pages: list[str],
    *,
    title: str | None = None,
    toc: list[list] | None = None,
) -> bytes:
    document = pymupdf.open()
    for page_text in pages:
        page = document.new_page()
        page.insert_textbox(
            pymupdf.Rect(40, 40, 560, 780),
            page_text,
            fontsize=11,
            fontname="helv",
        )
    if toc:
        document.set_toc(toc)
    if title:
        document.set_metadata({"title": title})
    data = document.tobytes()
    document.close()
    return data


def register_user(client, email: str = "alice@example.com", password: str = "correct horse battery") -> dict:
    response = client.post(
        "/api/v1/auth/register", json={"email": email, "password": password}
    )
    assert response.status_code == 201, response.text
    return response.json()


def auth_headers(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def upload_pdf(
    client,
    headers: dict[str, str],
    data: bytes,
    *,
    filename: str = "paper.pdf",
    title: str | None = None,
    content_type: str = "application/pdf",
):
    payload = {"title": title} if title is not None else {}
    return client.post(
        "/api/v1/documents",
        headers=headers,
        files={"file": (filename, io.BytesIO(data), content_type)},
        data=payload,
    )
