from __future__ import annotations

import uuid

import pytest

from app.llm.client import LLMClient, LLMResult
from app.llm.service import (
    generate_answer,
    generate_insights,
    is_document_summary_question,
    is_question_generation_request,
    spread_sources,
    validate_citations,
)
from app.retrieval.service import RetrievedChunk


def _chunk(page: int, content: str = "A grounded passage.") -> RetrievedChunk:
    return RetrievedChunk(
        chunk_id=page,
        document_id=uuid.UUID(int=1),
        document_title="A paper",
        page_start=page,
        page_end=page,
        section_heading=None,
        content=content,
        similarity=0.8,
    )


class FakeLLM:
    def __init__(self, content: str) -> None:
        self.content = content
        self.calls = 0
        self.messages: list[list[dict[str, str]]] = []

    def chat(self, messages, **kwargs) -> LLMResult:  # noqa: ANN001
        self.calls += 1
        self.messages.append(messages)
        return LLMResult(content=self.content, model="fake-model", routed_via="test/fake")


def test_validate_citations_normalizes_detailed_source_markers() -> None:
    answer, cited = validate_citations(
        "A claim 【1†L1-L4】 and another 【2†L8-L9】, plus invented 【9†L1】.", 2
    )
    assert answer == "A claim [1] and another [2], plus invented ."
    assert cited == {1, 2}


def test_validate_citations_keeps_valid_and_drops_invented_numbers() -> None:
    answer, cited = validate_citations("One claim [1], another [2], invented [9].", 2)
    assert "[1]" in answer
    assert "[2]" in answer
    assert "[9]" not in answer
    assert cited == {1, 2}


def test_answer_without_sources_does_not_call_model() -> None:
    llm = FakeLLM("should not be used")
    draft = generate_answer("What is this about?", [], llm)  # type: ignore[arg-type]
    assert llm.calls == 0
    assert draft.insufficient_evidence is True
    assert "couldn't find enough evidence" in draft.answer


def test_answer_uses_citations_and_refusal_detection() -> None:
    llm = FakeLLM("The paper uses page metadata [1]. It has no results yet [9].")
    draft = generate_answer("What does it do?", [_chunk(1)], llm)  # type: ignore[arg-type]
    assert draft.cited_indices == {1}
    assert "[9]" not in draft.answer
    assert draft.insufficient_evidence is False
    assert draft.model == "test/fake"


def test_refusal_is_flagged() -> None:
    llm = FakeLLM("The sources do not contain enough evidence to answer that.")
    draft = generate_answer("What is the population?", [_chunk(1)], llm)  # type: ignore[arg-type]
    assert draft.insufficient_evidence is True


def test_summary_requests_exact_bullet_count() -> None:
    llm = FakeLLM("- One finding [1].\n- Another finding [1].")
    draft = generate_answer(
        "Summarize this paper in 5 bullet points.", [_chunk(1)], llm
    )  # type: ignore[arg-type]
    prompt = llm.messages[-1][-1]["content"]
    assert "exactly 5 bullet points" in prompt
    assert "Pages consulted" not in draft.answer
    assert draft.cited_indices == {1}


def test_summary_converts_matching_paragraphs_to_requested_bullets() -> None:
    llm = FakeLLM("First point [1].\nSecond point [2].\nThird point [1].")
    draft = generate_answer(
        "Summarize this paper in 3 bullet points.", [_chunk(1), _chunk(2)], llm
    )  # type: ignore[arg-type]
    assert draft.answer.startswith("- First point [1].")
    assert "\n- Second point [2]." in draft.answer
    assert "\n- Third point [1]." in draft.answer


def test_summary_count_is_only_honored_for_a_requested_list() -> None:
    llm = FakeLLM("A summary of five experiments.")
    generate_answer("Summarize the five experiments in the paper.", [_chunk(1)], llm)  # type: ignore[arg-type]
    prompt = llm.messages[-1][-1]["content"]
    assert "exactly 5 bullet points" not in prompt


def test_summary_without_citations_adds_page_links() -> None:
    llm = FakeLLM("A plain summary with no bracketed citations.")
    draft = generate_answer("Summarize this paper.", [_chunk(1), _chunk(2)], llm)  # type: ignore[arg-type]
    assert draft.answer.endswith("Pages consulted: [1] [2]")
    assert draft.cited_indices == {1, 2}


def test_question_request_asks_for_numbered_list() -> None:
    llm = FakeLLM("1. What is RAG?\n2. Why cite?")
    generate_answer("Give me five important questions", [_chunk(1)], llm)  # type: ignore[arg-type]
    prompt = llm.messages[-1][-1]["content"]
    assert "exactly 5 numbered questions" in prompt


def test_document_summary_intent() -> None:
    assert is_document_summary_question("Summarize this paper for me")
    assert is_document_summary_question("Give me the key points")
    assert not is_document_summary_question("How are embeddings stored?")
    assert is_question_generation_request("Give me 5 important questions")


def test_insights_parse_fenced_json() -> None:
    fence = chr(96) * 3
    content = (
        "Here you go:\n"
        + fence
        + 'json\n{"summary": "A short summary.", '
        + '"key_points": ["Point one.", "Point two."], '
        + '"key_questions": ["Question one?", "Question two?"]}\n'
        + fence
    )
    llm = FakeLLM(content)
    insights = generate_insights("Paper", [_chunk(1)], llm)  # type: ignore[arg-type]
    assert insights.summary == "A short summary."
    assert insights.key_points == ["Point one.", "Point two."]
    assert insights.key_questions == ["Question one?", "Question two?"]


def test_insights_fall_back_to_raw_text_when_json_is_invalid() -> None:
    llm = FakeLLM("A plain-language summary without JSON.")
    insights = generate_insights("Paper", [_chunk(1)], llm)  # type: ignore[arg-type]
    assert "plain-language" in insights.summary
    assert insights.key_points == []


def test_insights_clean_numbered_questions() -> None:
    llm = FakeLLM(
        '{"summary": "S", "key_points": [], '
        '"key_questions": ["1. What is RAG?", "2) Why cite?"]}'
    )
    insights = generate_insights("Paper", [_chunk(1)], llm)  # type: ignore[arg-type]
    assert insights.key_questions == ["What is RAG?", "Why cite?"]


def test_spread_sources_covers_first_and_last_pages() -> None:
    chunks = [_chunk(page) for page in range(1, 21)]
    chosen = spread_sources(chunks, 5)
    assert len(chosen) == 5
    assert chosen[0].page_start == 1
    assert chosen[-1].page_start == 20


def test_insights_repairs_missing_questions() -> None:
    guide = (
        '{"summary": "A useful summary of the paper.", '
        '"key_points": ["Point one with evidence.", "Point two with evidence.", '
        '"Point three with evidence.", "Point four with evidence."], '
        '"key_questions": []}'
    )

    class SequencedLLM:
        def __init__(self) -> None:
            self.calls: list[list[dict[str, str]]] = []

        def chat(self, messages, **_kwargs) -> LLMResult:  # noqa: ANN001
            self.calls.append(messages)
            if len(self.calls) <= 2:
                return LLMResult(content=guide, model="fake-model")
            return LLMResult(
                content=(
                    "How does the method work?\n"
                    "What evidence supports the main claim?\n"
                    "Which limitation matters most?\n"
                    "How was the result evaluated?\n"
                    "What would a follow-up study test?"
                ),
                model="fake-model",
            )

    llm = SequencedLLM()
    insights = generate_insights("Paper", [_chunk(1)], llm)  # type: ignore[arg-type]

    assert len(llm.calls) == 3
    assert len(insights.key_questions) == 5
    assert insights.key_points[0] == "Point one with evidence."
    assert "Document title: Paper" in llm.calls[-1][1]["content"]


def test_insights_requires_text() -> None:
    with pytest.raises(ValueError):
        generate_insights("Empty", [], FakeLLM("{}"))  # type: ignore[arg-type]


def test_json_mode_retries_without_response_format_on_400(monkeypatch) -> None:
    requests: list[dict] = []

    class FakeResponse:
        def __init__(self, status_code: int, body: dict) -> None:
            self.status_code = status_code
            self._body = body

        def json(self) -> dict:
            return self._body

    class FakeClient:
        def __init__(self, **_kwargs) -> None:
            pass

        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

        def post(self, _url, *, headers, json):
            requests.append(dict(json))
            if len(requests) == 1:
                return FakeResponse(400, {"error": "response_format unsupported"})
            return FakeResponse(
                200,
                {
                    "model": "test-model",
                    "choices": [{"message": {"content": '{"summary": "ok"}'}}],
                },
            )

    monkeypatch.setattr("app.llm.client.httpx.Client", FakeClient)
    client = LLMClient(base_url="http://gateway/v1", api_key="test", model="test-model")
    result = client.chat([{"role": "user", "content": "hi"}], json_mode=True)

    assert result.content == '{"summary": "ok"}'
    assert len(requests) == 2
    assert requests[0]["response_format"] == {"type": "json_object"}
    assert "response_format" not in requests[1]
