import type { MouseEvent, ReactNode } from "react";
import ReactMarkdown, { type Components } from "react-markdown";
import { Link } from "react-router-dom";
import remarkGfm from "remark-gfm";

import { Icon } from "./Icon";
import type { AnswerResponse } from "../types/api";

const mdComponents: Components = {
  a: ({ href, children }: { href?: string; children?: ReactNode }) => {
    if (href?.startsWith("#cite-")) {
      return (
        <a className="citation-link" href={href}>
          {children}
        </a>
      );
    }
    return (
      <a href={href} target="_blank" rel="noreferrer">
        {children}
      </a>
    );
  },
};

export function citationMarkup(answer: string): string {
  const linked = answer.replace(/\[(\d{1,2})\]/g, "[$1](#cite-$1)");
  // Adjacent citations such as [1][4] otherwise render as one badge reading 14.
  return linked.replace(/(\]\(#cite-\d+\))(?=\[)/g, "$1 ");
}

export async function copyToClipboard(text: string): Promise<boolean> {
  try {
    await navigator.clipboard.writeText(text);
    return true;
  } catch {
    return false;
  }
}

/**
 * Scrolls to a numbered source card when a [n] citation is clicked.
 * Source cards must use the id "${answerId}-cite-${n}" and be <details> elements.
 */
function handleAnswerClick(event: MouseEvent<HTMLDivElement>, answerId: string) {
  const anchor = (event.target as HTMLElement).closest("a");
  if (!anchor) return;
  const href = anchor.getAttribute("href");
  if (!href?.startsWith("#cite-")) return;
  event.preventDefault();
  const index = href.replace("#cite-", "");
  const card = document.getElementById(`${answerId}-cite-${index}`);
  if (!card) return;
  if (card instanceof HTMLDetailsElement) card.open = true;
  card.scrollIntoView({ behavior: "smooth", block: "center" });
  card.classList.add("is-flashing");
  window.setTimeout(() => card.classList.remove("is-flashing"), 1400);
}

export function AnswerView({
  answer,
  answerId,
  footerAction,
}: {
  answer: AnswerResponse;
  answerId: string;
  footerAction?: ReactNode;
}) {
  const citedCount = answer.cited_source_count || answer.sources.length;
  return (
    <div className={`answer-card${answer.insufficient_evidence ? " answer-card-warning" : ""}`}>
      <header className="answer-header">
        <span className="answer-author">
          <span className="answer-avatar">
            <Icon name="sparkles" size={15} />
          </span>
          <span>
            <strong>PaperTrail</strong>
            <span className="answer-meta">
              {answer.insufficient_evidence
                ? "Needs stronger evidence"
                : `Grounded in ${citedCount} source${citedCount === 1 ? "" : "s"}`}
              {" · "}
              {(answer.elapsed_ms / 1000).toFixed(1)}s
            </span>
          </span>
        </span>
        <button
          type="button"
          className="icon-button"
          onClick={() => void copyToClipboard(answer.answer)}
          title="Copy answer"
          aria-label="Copy answer"
        >
          <Icon name="copy" size={16} />
        </button>
      </header>

      {answer.insufficient_evidence && (
        <div className="evidence-warning">
          <Icon name="alert" size={16} />
          <p>
            This answer is not fully supported by your library. Read the sources
            before relying on it.
          </p>
        </div>
      )}

      <div
        className="answer-markdown"
        onClick={(event) => handleAnswerClick(event, answerId)}
      >
        <ReactMarkdown remarkPlugins={[remarkGfm]} components={mdComponents}>
          {citationMarkup(answer.answer)}
        </ReactMarkdown>
      </div>

      {answer.sources.length > 0 ? (
        <div className="answer-sources">
          <div className="sources-heading">
            <span>
              <Icon name="quote" size={15} /> Sources
            </span>
            <span>{answer.sources.length} passages retrieved</span>
          </div>
          {answer.sources.map((source) => {
            const range =
              source.page_end && source.page_end !== source.page_start
                ? `pp. ${source.page_start}–${source.page_end}`
                : `p. ${source.page_start}`;
            return (
              <details
                key={source.chunk_id}
                id={`${answerId}-cite-${source.index}`}
                className={`source-card${source.cited ? " is-cited" : ""}`}
              >
                <summary>
                  <span className="source-index">{source.index}</span>
                  <span className="source-summary">
                    <span className="source-title-row">
                      <strong>{source.document_title}</strong>
                      <span className="source-page">{range}</span>
                      {source.cited && <span className="cited-tag">Cited</span>}
                    </span>
                    <span className="source-snippet">
                      {source.content.slice(0, 170)}
                      {source.content.length > 170 ? "…" : ""}
                    </span>
                  </span>
                  <Icon name="chevron-down" size={15} className="source-chevron" />
                </summary>
                <div className="source-body">
                  <p>{source.content}</p>
                  <Link
                    className="source-open"
                    to={`/documents/${source.document_id}?page=${source.page_start}&tab=reading`}
                  >
                    Open page {source.page_start} <Icon name="arrow-right" size={14} />
                  </Link>
                </div>
              </details>
            );
          })}
        </div>
      ) : (
        <div className="no-sources-note">
          <Icon name="search" size={16} />
          <p>No matching passage passed the evidence threshold.</p>
        </div>
      )}

      <footer className="answer-footer">
        <span>
          <Icon name="check" size={14} /> Answers are grounded in retrieved passages
        </span>
        {footerAction}
      </footer>
    </div>
  );
}

export function AnswerSkeleton({ question }: { question?: string }) {
  return (
    <div className="answer-card answer-pending">
      <header className="answer-header">
        <span className="answer-author">
          <span className="answer-avatar">
            <Icon name="sparkles" size={15} />
          </span>
          <span>
            <strong>PaperTrail</strong>
            <span className="answer-meta">
              {question ? `Reading your papers for “${question.slice(0, 60)}…”` : "Reading your papers…"}
            </span>
          </span>
        </span>
        <span className="typing-dots">
          <i />
          <i />
          <i />
        </span>
      </header>
      <div className="skeleton-lines">
        <span />
        <span />
        <span className="short" />
      </div>
      <p className="pending-note">
        Finding relevant passages, then writing an answer you can verify.
      </p>
    </div>
  );
}
