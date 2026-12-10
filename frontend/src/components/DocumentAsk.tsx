import { type KeyboardEvent, useEffect, useRef, useState } from "react";

import { AnswerSkeleton, AnswerView } from "./AnswerView";
import { Icon } from "./Icon";
import { useAuth } from "../context/AuthContext";
import { api } from "../services/api";
import type { AnswerResponse } from "../types/api";
import { errorMessage } from "../utils/format";

const STARTERS = [
  "Summarize this paper in five sentences.",
  "What is the central research question?",
  "What method did the authors use?",
  "Which results are statistically significant?",
  "What limitations do the authors admit?",
];

export function DocumentAsk({
  documentId,
  documentTitle,
  initialQuestion,
}: {
  documentId: string;
  documentTitle: string;
  initialQuestion?: string;
}) {
  const { token } = useAuth();
  const [question, setQuestion] = useState(initialQuestion ?? "");
  const [answer, setAnswer] = useState<AnswerResponse | null>(null);
  const [askedQuestion, setAskedQuestion] = useState("");
  const [loading, setLoading] = useState(Boolean(initialQuestion));
  const [error, setError] = useState<string | null>(null);
  const textareaRef = useRef<HTMLTextAreaElement>(null);

  async function run(text: string) {
    const trimmed = text.trim();
    if (!token || !trimmed || loading) return;
    setLoading(true);
    setError(null);
    setAskedQuestion(trimmed);
    setAnswer(null);
    try {
      const response = await api.answer(token, {
        question: trimmed,
        document_ids: [documentId],
        top_k: 8,
      });
      setAnswer(response);
    } catch (caught) {
      setError(errorMessage(caught));
    } finally {
      setLoading(false);
    }
  }

  // A question arriving from the study guide runs once, after the paper is loaded.
  useEffect(() => {
    const seed = initialQuestion?.trim();
    if (!seed || !token) return;
    void run(seed);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [initialQuestion, token, documentId]);

  function onKeyDown(event: KeyboardEvent<HTMLTextAreaElement>) {
    if (event.key === "Enter" && !event.shiftKey) {
      event.preventDefault();
      void run(question);
    }
  }

  return (
    <div className="doc-ask">
      {!answer && !loading ? (
        <div className="doc-ask-starters">
          <p className="insight-kicker">
            <Icon name="sparkles" size={15} /> Ask about this paper
          </p>
          <p className="doc-ask-hint">
            PaperTrail answers only from <strong>{documentTitle}</strong> and links
            every claim to the page it was taken from.
          </p>
          <div className="doc-ask-chips">
            {STARTERS.map((starter) => (
              <button
                type="button"
                key={starter}
                className="doc-ask-chip"
                onClick={() => {
                  setQuestion(starter);
                  void run(starter);
                }}
              >
                {starter}
              </button>
            ))}
          </div>
        </div>
      ) : null}

      {loading ? <AnswerSkeleton question={askedQuestion} /> : null}

      {answer ? (
        <div className="doc-ask-answer">
          <div className="user-message">
            <span className="user-badge">You</span>
            <p>{askedQuestion}</p>
          </div>
          <AnswerView answer={answer} answerId="document-answer" />
          <button
            type="button"
            className="text-button"
            onClick={() => {
              setAnswer(null);
              setQuestion("");
              window.setTimeout(() => textareaRef.current?.focus(), 30);
            }}
          >
            <Icon name="plus" size={14} /> Ask something else
          </button>
        </div>
      ) : null}

      {error ? (
        <div className="answer-error">
          <span className="answer-error-icon">
            <Icon name="alert" size={18} />
          </span>
          <div>
            <strong>The answer couldn't be generated.</strong>
            <p>{error}</p>
          </div>
        </div>
      ) : null}

      <form
        className="composer doc-ask-composer"
        onSubmit={(event) => {
          event.preventDefault();
          void run(question);
        }}
      >
        <textarea
          ref={textareaRef}
          rows={1}
          value={question}
          placeholder="Ask anything about this paper…"
          onChange={(event) => setQuestion(event.target.value)}
          onKeyDown={onKeyDown}
          aria-label="Ask a question about this paper"
        />
        <div className="composer-footer">
          <span className="composer-context">
            <Icon name="file" size={14} />
            {documentTitle}
          </span>
          <span className="composer-hint">
            Enter to ask · Shift + Enter for a new line
          </span>
          <button
            type="submit"
            className="composer-send"
            disabled={loading || !question.trim()}
            aria-label="Send question"
          >
            <Icon name="send" size={18} />
          </button>
        </div>
      </form>
    </div>
  );
}
