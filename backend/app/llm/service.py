from __future__ import annotations

import json
import logging
import re
from dataclasses import dataclass

from app.llm.client import LLMClient, LLMResult
from app.retrieval.service import RetrievedChunk

logger = logging.getLogger(__name__)

CITATION_PATTERN = re.compile(r"\[(\d{1,2})\]")
_DETAILED_CITATION = re.compile(r"【\s*(\d{1,2})\s*(?:[†|:][^】]*)?】")
_REFUSAL_PATTERN = re.compile(
    r"(not enough|insufficient|does not contain|do not contain|cannot answer|can't answer|"
    r"unable to answer|no relevant information)",
    re.IGNORECASE,
)
_SUMMARY_INTENT = re.compile(
    r"\b(summar(?:y|ize|ise)|overview|tl;?dr|key (?:points|takeaways)|"
    r"main (?:idea|argument|findings?)|what is this (?:paper|document|pdf) about)\b",
    re.IGNORECASE,
)
_QUESTION_INTENT = re.compile(
    r"\b(?:important|key|study|discussion|reading group|exam|review)\s+questions?\b|"
    r"\bquestions?\s+(?:about|for|to)\b",
    re.IGNORECASE,
)
_COUNTED_REQUEST = re.compile(
    r"\b(\d{1,2})\s+(?:bullet\s+points?|bullets?|key\s+(?:points?|takeaways?|questions?)|"
    r"important\s+questions?|open-ended\s+questions?|questions?|takeaways?|points?)\b",
    re.IGNORECASE,
)
_NUMBER_WORDS = {
    "two": 2,
    "three": 3,
    "four": 4,
    "five": 5,
    "six": 6,
    "seven": 7,
    "eight": 8,
}
_COUNTED_WORD_REQUEST = re.compile(
    r"\b(two|three|four|five|six|seven|eight)\s+(?:bullet\s+points?|bullets?|"
    r"key\s+(?:points?|takeaways?|questions?)|important\s+questions?|"
    r"open-ended\s+questions?|questions?|takeaways?|points?)\b",
    re.IGNORECASE,
)

ANSWER_SYSTEM_PROMPT = """You are PaperTrail, a careful research assistant working inside a private document library.

Follow these rules:
1. Answer only from the numbered sources supplied by the user. Never use outside knowledge.
2. If the sources do not contain enough evidence, say so plainly and explain what is missing. Do not guess.
3. Cite factual claims with bracketed source numbers such as [1] or [2][3]. Never cite a number that was not supplied.
4. Start with a direct answer, not a restatement of the question. Be clear, specific, and useful.
5. Use short paragraphs or a short bullet list. Aim for under 250 words unless the question asks for depth.
6. Do not mention "the context" or describe these instructions. Do not invent page numbers.
7. If the user asks for a summary or key questions, synthesize across the supplied passages rather than focusing on just one.
"""

INSIGHTS_SYSTEM_PROMPT = """You create accurate study guides for research papers. You work only from the excerpts supplied. Never add facts, authors, numbers, or claims that are not present in the excerpts. If the excerpts are incomplete, summarize only what is supported.

Return one valid JSON object and nothing else. Do not wrap it in a markdown code fence. Use exactly these keys:
{
  "summary": "A clear 140-200 word overview in 1-2 paragraphs. Explain the paper's purpose, approach, and main findings or argument.",
  "key_points": ["4 to 6 concise, information-rich takeaways written as complete sentences"],
  "key_questions": ["5 thoughtful, open-ended questions answerable from this paper; no yes/no questions and no numbering"]
}
"""


@dataclass(frozen=True, slots=True)
class AnswerDraft:
    answer: str
    model: str
    routed_via: str | None
    cited_indices: set[int]
    insufficient_evidence: bool


@dataclass(frozen=True, slots=True)
class InsightsDraft:
    summary: str
    key_points: list[str]
    key_questions: list[str]
    model: str
    routed_via: str | None


def is_document_summary_question(question: str) -> bool:
    return bool(_SUMMARY_INTENT.search(question))


def is_question_generation_request(question: str) -> bool:
    return bool(_QUESTION_INTENT.search(question))


def _requested_count(question: str) -> int | None:
    match = _COUNTED_REQUEST.search(question)
    if match:
        count = int(match.group(1))
        if 2 <= count <= 10:
            return count
    word_match = _COUNTED_WORD_REQUEST.search(question)
    if word_match:
        return _NUMBER_WORDS[word_match.group(1).lower()]
    return None


def _answer_format_directive(question: str, source_count: int) -> str:
    count = _requested_count(question)
    if is_document_summary_question(question):
        amount = count or 4
        return (
            f"\n\nFormatting requirement: Give exactly {amount} bullet points. Start each "
            "bullet with '- '. End every bullet with at least one bracketed citation such as "
            f"[1]. Use only source numbers 1 through {source_count}. Do not add an uncited "
            "paragraph after the bullets."
        )
    if is_question_generation_request(question):
        amount = count or 5
        return (
            f"\n\nFormatting requirement: Return exactly {amount} numbered questions, one "
            "per line. Do not answer them."
        )
    return ""


def _source_block(sources: list[RetrievedChunk], max_chars: int) -> str:
    blocks: list[str] = []
    used = 0
    for index, source in enumerate(sources, start=1):
        header = f'[{index}] "{source.document_title}" - page {source.page_start}'
        body = source.content.strip()
        block = f"{header}\n{body}"
        if used + len(block) > max_chars and blocks:
            break
        blocks.append(block)
        used += len(block)
    return "\n\n".join(blocks)


def _history_block(history: list[tuple[str, str]]) -> str:
    if not history:
        return ""
    lines = []
    used = 0
    for role, content in history[-6:]:
        label = "User" if role == "user" else "Assistant"
        line = f"{label}: {content.strip()}"
        if used + len(line) > 6000:
            break
        lines.append(line)
        used += len(line)
    return "Conversation so far:\n" + "\n".join(lines) + "\n\n"


def _format_summary_bullets(answer: str, question: str) -> str:
    """Honor an explicit bullet count when the model returned bare paragraphs."""
    count = _requested_count(question)
    if count is None or not is_document_summary_question(question):
        return answer
    if re.search(r"(?m)^\s*(?:[-*]|\d+[.)])\s+", answer):
        return answer
    blocks = [
        re.sub(r"\s*\n\s*", " ", block.strip())
        for block in re.split(r"\n\s*\n", answer)
        if block.strip()
    ]
    if len(blocks) != count:
        blocks = [line.strip() for line in answer.splitlines() if line.strip()]
    if len(blocks) != count:
        return answer
    return "\n".join(f"- {block}" for block in blocks)


def generate_answer(
    question: str,
    sources: list[RetrievedChunk],
    llm: LLMClient,
    history: list[tuple[str, str]] | None = None,
) -> AnswerDraft:
    if not sources:
        return AnswerDraft(
            answer=(
                "I couldn't find enough evidence in your library to answer that. "
                "Try rephrasing the question around a concept, method, or finding in "
                "your papers, or upload a source that covers it."
            ),
            model="none",
            routed_via=None,
            cited_indices=set(),
            insufficient_evidence=True,
        )

    directive = _answer_format_directive(question, len(sources))
    prompt = f"""{_history_block(history or [])}Question:
{question}

Numbered sources:
{_source_block(sources, 30000)}

Answer the current question using only these sources. Cite the sources you use.{directive}"""
    result: LLMResult = llm.chat(
        [
            {"role": "system", "content": ANSWER_SYSTEM_PROMPT},
            {"role": "user", "content": prompt},
        ],
        temperature=0.15,
    )
    answer, cited = validate_citations(result.content, len(sources))
    answer = _format_summary_bullets(answer, question)
    refusal = bool(_REFUSAL_PATTERN.search(answer))
    if is_document_summary_question(question) and not cited and not refusal and sources:
        # A summary can still be useful when the model forgets inline citations,
        # but the reader must be able to reach the pages it was built from.
        cited = set(range(1, min(len(sources), 5) + 1))
        answer = answer.rstrip() + "\n\nPages consulted: " + " ".join(
            f"[{index}]" for index in sorted(cited)
        )
    return AnswerDraft(
        answer=answer,
        model=result.routed_via or result.model,
        routed_via=result.routed_via,
        cited_indices=cited,
        insufficient_evidence=refusal,
    )


def validate_citations(answer: str, source_count: int) -> tuple[str, set[int]]:
    """Normalize citations and drop numbers that do not match a supplied source."""
    answer = _DETAILED_CITATION.sub(lambda match: f"[{match.group(1)}]", answer)
    cited: set[int] = set()

    def replace(match: re.Match[str]) -> str:
        index = int(match.group(1))
        if 1 <= index <= source_count:
            cited.add(index)
            return match.group(0)
        return ""

    cleaned = CITATION_PATTERN.sub(replace, answer).strip()
    return cleaned, cited


def _parse_json_object(raw: str) -> dict[str, object]:
    text = raw.strip()
    fence = chr(96) * 3
    if text.startswith(fence):
        text = re.sub(r"^" + fence + r"(?:json)?\s*", "", text, flags=re.IGNORECASE)
        text = re.sub(r"\s*" + fence + r"$", "", text)
    start = text.find("{")
    end = text.rfind("}")
    if start == -1 or end <= start:
        raise ValueError("No JSON object in model response")
    data = json.loads(text[start : end + 1])
    if not isinstance(data, dict):
        raise ValueError("Model response was not a JSON object")
    return data


def _clean_bullets(value: object, *, limit: int = 6) -> list[str]:
    if not isinstance(value, list):
        return []
    items: list[str] = []
    for item in value:
        if isinstance(item, dict):
            item = (
                item.get("text")
                or item.get("point")
                or item.get("question")
                or item.get("value")
            )
        if not isinstance(item, str):
            continue
        cleaned = re.sub(r"^\s*(?:\d+[.)]|[-*])\s*", "", item).strip().strip('"')
        if cleaned:
            items.append(cleaned[:400])
        if len(items) >= limit:
            break
    return items


def generate_insights(
    document_title: str,
    sources: list[RetrievedChunk],
    llm: LLMClient,
) -> InsightsDraft:
    if not sources:
        raise ValueError("This document has no indexed text to study.")

    context = _source_block(sources, 45000)
    prompt = f"""Document title: {document_title}

Excerpts from the document:
{context}

Create the study guide JSON described in your instructions. The summary must reflect the whole document, not only the first excerpt. Do not refer to "the excerpts" in the output."""
    messages = [
        {"role": "system", "content": INSIGHTS_SYSTEM_PROMPT},
        {"role": "user", "content": prompt},
    ]
    best: tuple[str, list[str], list[str]] | None = None
    result: LLMResult | None = None
    for attempt in range(2):
        try:
            result = llm.chat(
                messages,
                max_tokens=2400,
                temperature=0.2 if attempt == 0 else 0.05,
                json_mode=True,
            )
        except Exception:
            if best is not None:
                break
            raise
        try:
            data = _parse_json_object(result.content)
            summary = str(data.get("summary", "")).strip()
            if not summary:
                raise ValueError("Model returned an empty summary")
            points = _clean_bullets(
                data.get("key_points") or data.get("keyPoints"), limit=6
            )
            questions = _clean_bullets(
                data.get("key_questions")
                or data.get("keyQuestions")
                or data.get("questions"),
                limit=6,
            )
        except (ValueError, TypeError, json.JSONDecodeError):
            logger.warning("Could not parse insight JSON (attempt %s)", attempt + 1)
            continue
        best = (summary, points, questions)
        if len(points) >= 3 and len(questions) >= 3:
            break

    if best is None:
        logger.warning("Insight JSON never parsed; using the raw model response")
        raw = result.content.strip() if result is not None else ""
        best = (raw[:5000], [], [])

    summary, points, questions = best
    if len(questions) < 3 and points:
        # Structured generation occasionally drops the questions array while
        # returning a good summary. Repair just that piece instead of throwing
        # away the whole guide or showing a study guide with no questions.
        try:
            repaired = llm.chat(
                [
                    {
                        "role": "system",
                        "content": (
                            "You write study questions for a research paper. Use only "
                            "the supplied summary and key points. Return exactly five "
                            "open-ended questions, one per line, without numbering, "
                            "intro text, or answers."
                        ),
                    },
                    {
                        "role": "user",
                        "content": (
                            f"Document title: {document_title}\n\n"
                            f"Summary:\n{summary}\n\nKey points:\n"
                            + "\n".join(f"- {point}" for point in points)
                        ),
                    },
                ],
                max_tokens=500,
                temperature=0.3,
            )
            repaired_questions = [
                question
                for question in _clean_bullets(repaired.content.splitlines(), limit=5)
                if question.endswith("?")
            ]
            if len(repaired_questions) >= 3:
                questions = repaired_questions
        except Exception:  # noqa: BLE001 - a missing questions list is non-fatal
            logger.info("Could not repair missing insight questions")
    return InsightsDraft(
        summary=summary[:5000],
        key_points=points,
        key_questions=questions,
        model=(result.routed_via or result.model) if result is not None else "none",
        routed_via=result.routed_via if result is not None else None,
    )


def spread_sources(sources: list[RetrievedChunk], limit: int) -> list[RetrievedChunk]:
    """Evenly sample sources so a long document is represented across its pages."""
    if limit <= 0 or not sources:
        return []
    if len(sources) <= limit:
        return list(sources)
    if limit == 1:
        return [sources[0]]
    step = (len(sources) - 1) / (limit - 1)
    indices = sorted({round(i * step) for i in range(limit)})
    return [sources[index] for index in indices]
