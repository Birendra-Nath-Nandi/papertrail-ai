import { useEffect, useRef, useState } from "react";
import { Link, useNavigate } from "react-router-dom";

import { Icon } from "./Icon";
import { useAuth } from "../context/AuthContext";
import { api } from "../services/api";
import type { DocumentInsights, DocumentRecord } from "../types/api";
import { errorMessage, formatDate } from "../utils/format";

interface StudyGuideProps {
  document: DocumentRecord;
}

export function StudyGuide({ document }: StudyGuideProps) {
  const { token } = useAuth();
  const navigate = useNavigate();
  const [insights, setInsights] = useState<DocumentInsights | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const requestedRef = useRef<string | null>(null);

  const ready = document.processing_status === "ready";
  const requestKey = `${document.id}:${ready}`;

  useEffect(() => {
    if (!token || !ready) {
      setLoading(false);
      return;
    }
    // React StrictMode mounts effects twice in development; generating a study
    // guide costs a full model call, so only ask for it once per document.
    if (requestedRef.current === requestKey) return;
    requestedRef.current = requestKey;
    setLoading(true);
    setError(null);
    api
      .insights(token, document.id)
      .then((result) => {
        if (requestedRef.current === requestKey) setInsights(result);
      })
      .catch((caught) => {
        if (requestedRef.current === requestKey) setError(errorMessage(caught));
      })
      .finally(() => {
        if (requestedRef.current === requestKey) setLoading(false);
      });
  }, [token, document.id, ready, requestKey]);

  async function regenerate() {
    if (!token) return;
    setLoading(true);
    setError(null);
    try {
      setInsights(await api.insights(token, document.id, true));
    } catch (caught) {
      setError(errorMessage(caught));
    } finally {
      setLoading(false);
    }
  }

  function ask(question: string) {
    navigate(`/ask?doc=${document.id}&q=${encodeURIComponent(question)}`);
  }

  if (!ready) {
    return (
      <section className="insight-empty">
        <span className="empty-panel-icon">
          <Icon name="clock" size={22} />
        </span>
        <h2>The study guide is being prepared</h2>
        <p>
          PaperTrail is still extracting the text from this PDF. As soon as indexing
          finishes, the summary and key questions will appear here automatically.
        </p>
      </section>
    );
  }

  if (loading && !insights) {
    return (
      <section className="insight-loading" role="status">
        <div className="insight-card-head">
          <span className="glyph">
            <Icon name="sparkles" size={16} />
          </span>
          <h2>Reading the whole paper…</h2>
        </div>
        <p>
          Summarizing every page, pulling out the key points, and drafting questions
          you can answer with this paper. First run takes about ten seconds.
        </p>
        <div className="skeleton-lines">
          <span />
          <span />
          <span />
          <span className="short" />
        </div>
      </section>
    );
  }

  if (error && !insights) {
    return (
      <section className="insight-empty">
        <span className="empty-panel-icon">
          <Icon name="alert" size={22} />
        </span>
        <h2>The study guide could not be generated</h2>
        <p>{error}</p>
        <button type="button" className="button secondary" onClick={() => void regenerate()}>
          <Icon name="refresh" size={16} /> Try again
        </button>
      </section>
    );
  }

  if (!insights) return null;

  return (
    <div className="study-guide">
      {error ? (
        <p className="form-error" role="alert">
          {error}
        </p>
      ) : null}
      <section className="insight-hero">
        <div className="insight-hero-head">
          <span className="insight-kicker">
            <Icon name="sparkles" size={15} /> AI study guide
          </span>
          <button
            type="button"
            className="button ghost small"
            onClick={() => void regenerate()}
            disabled={loading}
            title="Regenerate the summary and questions"
          >
            <Icon name="refresh" size={15} />
            {loading ? "Regenerating…" : "Regenerate"}
          </button>
        </div>
        <h2>What this paper says</h2>
        <p className="insight-summary">{insights.summary}</p>
        <div className="insight-tools">
          <span>
            {insights.source_pages.length} page
            {insights.source_pages.length === 1 ? "" : "s"} read
            {insights.source_pages.length > 0
              ? ` · first at p. ${insights.source_pages[0]}`
              : ""}
          </span>
          <span>· model {insights.model}</span>
          <span>· {formatDate(insights.generated_at)}</span>
          <span className="spacer" />
          <button
            type="button"
            className="text-button"
            onClick={() => ask("Summarize this paper in 5 bullet points with citations.")}
          >
            Ask a follow-up <Icon name="arrow-right" size={14} />
          </button>
        </div>
      </section>

      <div className="insight-grid">
        <section className="insight-card">
          <div className="insight-card-head">
            <span className="glyph">
              <Icon name="layers" size={16} />
            </span>
            <h3>Key points</h3>
            <span className="insight-card-count">
              {insights.key_points.length} found
            </span>
          </div>
          {insights.key_points.length ? (
            <ol className="key-points">
              {insights.key_points.map((point, index) => (
                <li key={index}>{point}</li>
              ))}
            </ol>
          ) : (
            <p className="muted small">
              No distinct key points were extracted. Try regenerating the guide.
            </p>
          )}
        </section>

        <section className="insight-card">
          <div className="insight-card-head">
            <span className="glyph">
              <Icon name="quote" size={16} />
            </span>
            <h3>Questions to answer</h3>
            <span className="insight-card-count">
              {insights.key_questions.length} ready
            </span>
          </div>
          {insights.key_questions.length ? (
            <ul className="question-list">
              {insights.key_questions.map((question, index) => (
                <li key={index}>
                  <button
                    type="button"
                    className="question-item"
                    onClick={() => ask(question)}
                    title="Ask PaperTrail to answer this from the paper"
                  >
                    <span className="question-mark">{index + 1}</span>
                    <span className="question-text">{question}</span>
                    <span className="question-cta">
                      Ask <Icon name="arrow-right" size={13} />
                    </span>
                  </button>
                </li>
              ))}
            </ul>
          ) : (
            <p className="muted small">
              No questions were generated for this paper yet.
            </p>
          )}
          <Link
            className="text-button"
            to={`/documents/${document.id}?tab=reading`}
          >
            Read the extracted pages <Icon name="arrow-right" size={14} />
          </Link>
        </section>
      </div>
    </div>
  );
}
