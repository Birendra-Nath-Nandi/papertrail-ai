from __future__ import annotations

import pytest

from app.api.deps import get_llm
from app.llm.client import LLMResult
from app.main import app
from tests.helpers import auth_headers, make_pdf, register_user, upload_pdf

PAGE_ONE = (
    "PaperTrail retrieves passages with a semantic search model. Every chunk keeps its "
    "page number so that an answer can cite a specific page. The language model is "
    "instructed to use only the retrieved passages."
)
PAGE_TWO = (
    "The evaluation measures citation accuracy and answer groundedness. A response is "
    "considered insufficient when the library does not contain enough evidence."
)
INSIGHT_JSON = (
    '{"summary": "This paper describes a retrieval system that keeps page metadata for '
    'verifiable citations.", '
    '"key_points": ["Passages retain page numbers.", '
    '"Answers are constrained to retrieved evidence.", '
    '"Citations that do not match a retrieved passage are removed."], '
    '"key_questions": ["How are citations verified?", '
    '"When should the system decline to answer?", '
    '"Which chunk boundaries keep citations readable?"]}'
)


class FakeLLM:
    def __init__(self) -> None:
        self.content = "The system keeps page metadata so answers can cite a page [1]."
        self.calls = 0

    def chat(self, messages, **kwargs) -> LLMResult:  # noqa: ANN001
        self.calls += 1
        return LLMResult(content=self.content, model="fake-model", routed_via="test/fake")


@pytest.fixture()
def fake_llm():
    fake = FakeLLM()
    app.dependency_overrides[get_llm] = lambda: fake
    yield fake
    app.dependency_overrides.pop(get_llm, None)


def _setup(client):
    body = register_user(client)
    headers = auth_headers(body["access_token"])
    document = upload_pdf(
        client, headers, make_pdf([PAGE_ONE, PAGE_TWO]), filename="grounded.pdf"
    ).json()
    return headers, document


def test_answer_returns_grounded_text_and_cited_sources(client, fake_llm) -> None:
    headers, document = _setup(client)
    fake_llm.content = "Page metadata makes each answer verifiable [1]."
    response = client.post(
        "/api/v1/answer",
        headers=headers,
        json={
            "question": "semantic search model page number",
            "document_ids": [document["id"]],
        },
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["answer"] == "Page metadata makes each answer verifiable [1]."
    assert body["sources"]
    assert body["sources"][0]["cited"] is True
    assert body["sources"][0]["page_start"] == 1
    assert body["documents_searched"] == 1
    assert body["insufficient_evidence"] is False
    assert body["cited_source_count"] == 1
    assert body["model"] == "test/fake"
    assert fake_llm.calls == 1


def test_answer_refuses_cleanly_when_nothing_is_retrieved(client, fake_llm) -> None:
    headers, _document = _setup(client)
    fake_llm.content = "This should not be requested."
    response = client.post(
        "/api/v1/answer",
        headers=headers,
        json={"question": "quantum chromodynamics lattice confinement"},
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["sources"] == []
    assert body["insufficient_evidence"] is True
    assert "couldn't find enough evidence" in body["answer"]
    assert fake_llm.calls == 0


def test_summary_request_uses_the_whole_document(client, fake_llm) -> None:
    headers, document = _setup(client)
    fake_llm.content = "The paper explains page-aware retrieval and grounded answering [1][2]."
    response = client.post(
        "/api/v1/answer",
        headers=headers,
        json={"question": "Summarize this paper", "document_ids": [document["id"]]},
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert len(body["sources"]) == 2
    assert {source["page_start"] for source in body["sources"]} == {1, 2}
    assert body["cited_source_count"] == 2


def test_document_insights_are_generated_and_cached(client, fake_llm) -> None:
    headers, document = _setup(client)
    fake_llm.content = INSIGHT_JSON
    first = client.post(
        f"/api/v1/documents/{document['id']}/insights", headers=headers
    )
    assert first.status_code == 200, first.text
    body = first.json()
    assert body["cached"] is False
    assert "page metadata" in body["summary"]
    assert len(body["key_points"]) == 3
    assert len(body["key_questions"]) == 3
    assert body["source_pages"] == [1, 2]
    assert fake_llm.calls == 1

    second = client.post(
        f"/api/v1/documents/{document['id']}/insights", headers=headers
    )
    assert second.status_code == 200
    assert second.json()["cached"] is True
    assert fake_llm.calls == 1

    refreshed = client.post(
        f"/api/v1/documents/{document['id']}/insights?refresh=true", headers=headers
    )
    assert refreshed.status_code == 200
    assert refreshed.json()["cached"] is False
    assert fake_llm.calls == 2


def test_insights_only_for_owned_documents(client, fake_llm) -> None:
    _headers, document = _setup(client)
    other = register_user(client, email="bob@example.com")
    other_headers = auth_headers(other["access_token"])
    response = client.post(
        f"/api/v1/documents/{document['id']}/insights", headers=other_headers
    )
    assert response.status_code == 404
    assert fake_llm.calls == 0
