import {
  type FormEvent,
  type KeyboardEvent,
  useCallback,
  useEffect,
  useMemo,
  useRef,
  useState,
} from "react";
import { Link, useSearchParams } from "react-router-dom";

import { AnswerSkeleton, AnswerView } from "../components/AnswerView";
import { Icon } from "../components/Icon";
import { useAuth } from "../context/AuthContext";
import { api } from "../services/api";
import type {
  AnswerHistoryTurn,
  AnswerResponse,
  Collection,
  DocumentSummary,
} from "../types/api";
import { errorMessage } from "../utils/format";

type Scope =
  | { type: "all" }
  | { type: "document"; id: string }
  | { type: "collection"; id: string };

interface Turn {
  id: string;
  question: string;
  answer?: AnswerResponse;
  error?: string;
}

const SUGGESTIONS = [
  {
    icon: "book" as const,
    title: "Summarize the argument",
    prompt: "Summarize the main argument and key findings of this paper.",
  },
  {
    icon: "sparkles" as const,
    title: "Find the important questions",
    prompt: "Give me five important questions this paper helps me answer.",
  },
  {
    icon: "layers" as const,
    title: "Compare the sources",
    prompt: "Compare the methods and findings across my sources.",
  },
  {
    icon: "quote" as const,
    title: "Surface the limitations",
    prompt: "What limitations or open questions do the authors acknowledge?",
  },
];

function scopeFromParams(params: URLSearchParams): Scope {
  const doc = params.get("doc");
  const collection = params.get("collection");
  if (doc) return { type: "document", id: doc };
  if (collection) return { type: "collection", id: collection };
  return { type: "all" };
}

function scopeToUrlParams(scope: Scope): { doc?: string; collection?: string } {
  if (scope.type === "document") return { doc: scope.id };
  if (scope.type === "collection") return { collection: scope.id };
  return {};
}

function scopeToRequest(scope: Scope): { document_ids?: string[]; collection_id?: string } {
  if (scope.type === "document") return { document_ids: [scope.id] };
  if (scope.type === "collection") return { collection_id: scope.id };
  return {};
}

export function AskPage() {
  const { token } = useAuth();
  const [searchParams, setSearchParams] = useSearchParams();
  const scope = useMemo(() => scopeFromParams(searchParams), [searchParams]);
  const scopeKey = searchParams.toString();
  const queryParam = searchParams.get("q") ?? "";

  const [documents, setDocuments] = useState<DocumentSummary[]>([]);
  const [collections, setCollections] = useState<Collection[]>([]);
  const [libraryLoading, setLibraryLoading] = useState(true);
  const [libraryError, setLibraryError] = useState<string | null>(null);
  const [turns, setTurns] = useState<Turn[]>([]);
  const [draft, setDraft] = useState("");
  const [composerFocused, setComposerFocused] = useState(false);

  const endRef = useRef<HTMLDivElement>(null);
  const textareaRef = useRef<HTMLTextAreaElement>(null);
  const autoAskedRef = useRef<string | null>(null);
  const pending = turns.some((turn) => !turn.answer && !turn.error);

  const activeDocument =
    scope.type === "document"
      ? documents.find((document) => document.id === scope.id)
      : undefined;
  const activeCollection =
    scope.type === "collection"
      ? collections.find((collection) => collection.id === scope.id)
      : undefined;
  const composerScopeLabel =
    activeDocument?.title ?? activeCollection?.name ?? "All papers";

  useEffect(() => {
    if (!token) return;
    let cancelled = false;
    setLibraryLoading(true);
    Promise.all([api.allReadyDocuments(token), api.collections.list(token)])
      .then(([docs, collectionList]) => {
        if (cancelled) return;
        setDocuments(docs);
        setCollections(collectionList);
        setLibraryError(null);
      })
      .catch((caught) => {
        if (!cancelled) setLibraryError(errorMessage(caught));
      })
      .finally(() => {
        if (!cancelled) setLibraryLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [token]);

  useEffect(() => {
    if (searchParams.get("new") !== "1") return;
    setTurns([]);
    setDraft("");
    const next = new URLSearchParams(searchParams);
    next.delete("new");
    next.delete("q");
    setSearchParams(next, { replace: true });
  }, [searchParams, setSearchParams]);

  const requestHistory = useCallback((items: Turn[]): AnswerHistoryTurn[] => {
    const history: AnswerHistoryTurn[] = [];
    for (const turn of items) {
      if (turn.answer) {
        history.push({ role: "user", content: turn.question });
        history.push({ role: "assistant", content: turn.answer.answer });
      }
    }
    return history.slice(-6);
  }, []);

  const submitQuestion = useCallback(
    (raw: string) => {
      const question = raw.trim();
      if (!token || !question || pending) return;
      const priorTurns = turns;
      const turnId =
        typeof crypto !== "undefined" && "randomUUID" in crypto
          ? crypto.randomUUID()
          : `turn-${Date.now()}`;
      setTurns((current) => [...current, { id: turnId, question }]);
      setDraft("");

      api
        .answer(token, {
          question,
          top_k: 8,
          history: requestHistory(priorTurns),
          ...scopeToRequest(scope),
        })
        .then((answer) => {
          setTurns((current) =>
            current.map((turn) => (turn.id === turnId ? { ...turn, answer } : turn)),
          );
        })
        .catch((caught) => {
          setTurns((current) =>
            current.map((turn) =>
              turn.id === turnId ? { ...turn, error: errorMessage(caught) } : turn,
            ),
          );
        });
    },
    [pending, requestHistory, scope, token, turns],
  );

  useEffect(() => {
    if (!queryParam) return;
    const key = `${queryParam}|${scopeKey}`;
    if (autoAskedRef.current === key) return;
    autoAskedRef.current = key;
    submitQuestion(queryParam);
  }, [queryParam, scopeKey, submitQuestion]);

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: "smooth", block: "end" });
  }, [turns.length, pending]);

  useEffect(() => {
    const textarea = textareaRef.current;
    if (!textarea) return;
    textarea.style.height = "auto";
    textarea.style.height = `${Math.min(textarea.scrollHeight, 180)}px`;
  }, [draft]);

  function changeScope(next: Scope) {
    const params = new URLSearchParams(searchParams);
    params.delete("doc");
    params.delete("collection");
    params.delete("q");
    Object.entries(scopeToUrlParams(next)).forEach(([key, value]) => {
      if (value) params.set(key, value);
    });
    if (turns.length > 0) setTurns([]);
    setSearchParams(params, { replace: true });
  }

  function handleScopeChange(value: string) {
    if (value === "all") {
      changeScope({ type: "all" });
    } else if (value.startsWith("doc:")) {
      changeScope({ type: "document", id: value.slice(4) });
    } else if (value.startsWith("collection:")) {
      changeScope({ type: "collection", id: value.slice(11) });
    }
  }

  function handleSubmit(event: FormEvent) {
    event.preventDefault();
    submitQuestion(draft);
  }

  function handleComposerKeyDown(event: KeyboardEvent<HTMLTextAreaElement>) {
    if (event.key === "Enter" && !event.shiftKey) {
      event.preventDefault();
      submitQuestion(draft);
    }
  }

  const scopeValue =
    scope.type === "document"
      ? `doc:${scope.id}`
      : scope.type === "collection"
        ? `collection:${scope.id}`
        : "all";

  if (libraryLoading) {
    return (
      <div className="view ask-view">
        <div className="ask-loading">
          <span className="loader-orbit" />
          <p>Opening your research desk…</p>
        </div>
      </div>
    );
  }

  if (libraryError) {
    return (
      <div className="view ask-view">
        <div className="empty-panel">
          <span className="empty-panel-icon"><Icon name="alert" size={24} /></span>
          <h1>We couldn't open your library.</h1>
          <p>{libraryError}</p>
          <button type="button" className="button secondary" onClick={() => window.location.reload()}>
            Try again
          </button>
        </div>
      </div>
    );
  }

  const isEmptyLibrary = documents.length === 0;
  const hasConversation = turns.length > 0;

  return (
    <div className={`view ask-view${hasConversation ? " has-conversation" : ""}`}>
      <header className="ask-header">
        <div>
          <p className="eyebrow">
            <span className="eyebrow-dot" /> Research desk
          </p>
          <h1>{hasConversation ? "Ask your library." : "What do you want to understand?"}</h1>
          <p className="ask-subtitle">
            PaperTrail reads your PDFs, finds the evidence, and writes an answer with
            page-level citations.
          </p>
        </div>
        <div className="scope-wrap">
          <span className="scope-label">Searching</span>
          <label className="scope-select">
            <Icon
              name={scope.type === "all" ? "library" : scope.type === "document" ? "file" : "collection"}
              size={16}
            />
            <select
              value={scopeValue}
              onChange={(event) => handleScopeChange(event.target.value)}
              aria-label="Choose which papers to search"
            >
              <option value="all">All papers</option>
              {documents.length > 0 && (
                <optgroup label="Papers">
                  {[...documents]
                    .sort((a, b) => a.title.localeCompare(b.title))
                    .map((document) => (
                      <option key={document.id} value={`doc:${document.id}`}>
                        {document.title}
                      </option>
                    ))}
                </optgroup>
              )}
              {collections.length > 0 && (
                <optgroup label="Collections">
                  {collections.map((collection) => (
                    <option key={collection.id} value={`collection:${collection.id}`}>
                      {collection.name}
                    </option>
                  ))}
                </optgroup>
              )}
            </select>
            <Icon name="chevron-down" size={14} />
          </label>
          <span className="scope-count">
            {scope.type === "document"
              ? "This paper only"
              : scope.type === "collection"
                ? `${activeCollection?.document_count ?? 0} paper${activeCollection?.document_count === 1 ? "" : "s"} in this collection`
                : `${documents.length} paper${documents.length === 1 ? "" : "s"} indexed`}
          </span>
        </div>
      </header>


      {isEmptyLibrary ? (
        <section className="empty-panel ask-empty-library">
          <span className="empty-panel-icon"><Icon name="book" size={26} /></span>
          <h2>Your research desk is empty.</h2>
          <p>
            Upload a paper first. PaperTrail indexes every page, then answers questions
            and builds a study guide from it.
          </p>
          <Link className="button primary" to="/?upload=1">
            <Icon name="upload" size={17} />
            Upload your first paper
          </Link>
        </section>
      ) : (
        <>
          {!hasConversation && (
            <section className="ask-empty">
              {activeDocument ? (
                <div className="focus-card" style={{ marginBottom: "1rem" }}>
                  <span className="source-stack-glyph">
                    <Icon name="file" size={16} />
                  </span>
                  <div>
                    <strong>Asking only “{activeDocument.title}”</strong>
                    <p>
                      Every answer comes from this paper alone.{" "}
                      <button
                        type="button"
                        className="text-button"
                        onClick={() => changeScope({ type: "all" })}
                      >
                        Search all papers instead
                      </button>
                    </p>
                  </div>
                </div>
              ) : null}
              <div className="ask-prompt-grid">
                {SUGGESTIONS.map((suggestion) => (
                  <button
                    type="button"
                    key={suggestion.title}
                    className="prompt-card"
                    onClick={() => submitQuestion(suggestion.prompt)}
                  >
                    <span className="prompt-card-icon"><Icon name={suggestion.icon} size={18} /></span>
                    <span>
                      <strong>{suggestion.title}</strong>
                      <span>{suggestion.prompt}</span>
                    </span>
                    <Icon name="arrow-right" size={16} className="prompt-arrow" />
                  </button>
                ))}
              </div>
              {!activeDocument ? <div className="source-stack">
                <div className="source-stack-heading">
                  <span className="source-stack-glyph"><Icon name="layers" size={16} /></span>
                  <div>
                    <strong>On your desk</strong>
                    <p>{documents.length} indexed {documents.length === 1 ? "paper" : "papers"} ready to read</p>
                  </div>
                </div>
                <div className="source-stack-titles">
                  {documents.slice(0, 4).map((document) => (
                    <Link key={document.id} to={`/documents/${document.id}`} className="source-stack-item">
                      <Icon name="file" size={14} />
                      <span>{document.title}</span>
                      {document.page_count ? <em>{document.page_count}p</em> : null}
                    </Link>
                  ))}
                  {documents.length > 4 ? <span className="source-stack-more">+{documents.length - 4} more</span> : null}
                </div>
              </div> : null}
            </section>
          )}

          {hasConversation && (
            <section className="conversation" aria-live="polite">
              {turns.map((turn, index) => {
                const answerId = `answer-${turn.id}`;
                return (
                  <article className="turn" key={turn.id}>
                    <div className="user-message">
                      <span className="user-badge">You</span>
                      <p>{turn.question}</p>
                    </div>

                    {turn.answer ? (
                      <AnswerView
                        answer={turn.answer}
                        answerId={answerId}
                        footerAction={
                          index === turns.length - 1 ? (
                            <button
                              type="button"
                              className="text-button"
                              onClick={() => textareaRef.current?.focus()}
                            >
                              Ask a follow-up <Icon name="arrow-right" size={14} />
                            </button>
                          ) : undefined
                        }
                      />
                    ) : turn.error ? (
                      <div className="answer-error">
                        <span className="answer-error-icon"><Icon name="alert" size={18} /></span>
                        <div>
                          <strong>The answer couldn't be generated.</strong>
                          <p>{turn.error}</p>
                        </div>
                        <button
                          type="button"
                          className="button secondary small"
                          onClick={() => {
                            setTurns((current) => current.filter((item) => item.id !== turn.id));
                            submitQuestion(turn.question);
                          }}
                        >
                          Try again
                        </button>
                      </div>
                    ) : (
                      <AnswerSkeleton />
                    )}
                  </article>
                );
              })}
              <div ref={endRef} />
            </section>
          )}

          <form
            className={`composer${composerFocused ? " is-focused" : ""}`}
            onSubmit={handleSubmit}
          >
            <textarea
              ref={textareaRef}
              rows={1}
              value={draft}
              placeholder="Ask about methods, findings, limitations…"
              onChange={(event) => setDraft(event.target.value)}
              onFocus={() => setComposerFocused(true)}
              onBlur={() => setComposerFocused(false)}
              onKeyDown={handleComposerKeyDown}
              aria-label="Ask a question about your papers"
            />
            <div className="composer-footer">
              <span className="composer-context">
                <Icon name="layers" size={14} />
                {composerScopeLabel}
              </span>
              <span className="composer-hint">Enter to ask · Shift + Enter for a new line</span>
              <button
                type="submit"
                className="composer-send"
                disabled={!draft.trim() || pending}
                aria-label="Send question"
              >
                <Icon name="send" size={18} />
              </button>
            </div>
          </form>
          <p className="ask-disclaimer">
            AI can make mistakes. Follow the citation to the page before you trust a claim.
          </p>
        </>
      )}
    </div>
  );
}
