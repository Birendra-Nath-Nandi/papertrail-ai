import { useCallback, useEffect, useRef, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";

import { ErrorState } from "../components/AsyncState";
import { useAuth } from "../context/AuthContext";
import { api } from "../services/api";
import type { Collection, DocumentSummary, Meta, SearchResponse } from "../types/api";
import { errorMessage, formatSimilarity, highlightParts, pageLabel } from "../utils/format";

type ScopeMode = "workspace" | "document" | "collection";

export function SearchPage() {
  const { token } = useAuth();
  const [searchParams, setSearchParams] = useSearchParams();
  const [query, setQuery] = useState("");
  const [scope, setScope] = useState<ScopeMode>("workspace");
  const [documentId, setDocumentId] = useState("");
  const [collectionId, setCollectionId] = useState("");
  const [documents, setDocuments] = useState<DocumentSummary[]>([]);
  const [collections, setCollections] = useState<Collection[]>([]);
  const [meta, setMeta] = useState<Meta | null>(null);
  const [topK, setTopK] = useState(10);
  const [response, setResponse] = useState<SearchResponse | null>(null);
  const [searchedQuery, setSearchedQuery] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [optionsError, setOptionsError] = useState<string | null>(null);
  const resultsRef = useRef<HTMLElement | null>(null);

  useEffect(() => {
    if (!response) return;
    const timer = window.setTimeout(() => {
      resultsRef.current?.scrollIntoView({ behavior: "smooth", block: "start" });
    }, 80);
    return () => window.clearTimeout(timer);
  }, [response]);

  const executeSearch = useCallback(
    async (
      text: string,
      scopeMode: ScopeMode,
      docId: string,
      colId: string,
      limit: number,
    ) => {
      if (!token || !text.trim()) return;
      setLoading(true);
      setError(null);
      try {
        const result = await api.search(token, {
          query: text.trim(),
          top_k: limit,
          ...(scopeMode === "document" && docId ? { document_ids: [docId] } : {}),
          ...(scopeMode === "collection" && colId ? { collection_id: colId } : {}),
        });
        setResponse(result);
        setSearchedQuery(text.trim());
      } catch (caught) {
        setError(errorMessage(caught));
      } finally {
        setLoading(false);
      }
    },
    [token],
  );

  useEffect(() => {
    if (!token) return;
    let cancelled = false;
    Promise.all([api.allReadyDocuments(token), api.collections.list(token), api.meta()])
      .then(([documentList, collectionList, metadata]) => {
        if (cancelled) return;
        setDocuments(documentList);
        setCollections(collectionList);
        setMeta(metadata);

        const docParam = searchParams.get("doc") ?? "";
        const collectionParam = searchParams.get("collection") ?? "";
        const queryParam = searchParams.get("q") ?? "";
        const initialScope: ScopeMode = collectionParam ? "collection" : docParam ? "document" : "workspace";
        setDocumentId(docParam);
        setCollectionId(collectionParam);
        setScope(initialScope);
        if (queryParam) {
          setQuery(queryParam);
          void executeSearch(queryParam, initialScope, docParam, collectionParam, 10);
        }
      })
      .catch((caught: unknown) => {
        if (!cancelled) setOptionsError(errorMessage(caught));
      });
    return () => {
      cancelled = true;
    };
    // The search params are read once on mount to seed a deep link.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [token]);

  function submit(event: React.FormEvent) {
    event.preventDefault();
    if (!query.trim()) return;
    const next = new URLSearchParams({ q: query.trim() });
    if (scope === "document" && documentId) next.set("doc", documentId);
    if (scope === "collection" && collectionId) next.set("collection", collectionId);
    setSearchParams(next, { replace: true });
    void executeSearch(query, scope, documentId, collectionId, topK);
  }

  function changeScope(next: ScopeMode) {
    setScope(next);
  }

  if (!token) return null;

  return (
    <div className="search-page">
      <header className="page-heading">
        <div>
          <p className="eyebrow">Semantic retrieval</p>
          <h1>Find the evidence</h1>
          <p className="page-subtitle">
            Ask in your own words. PaperTrail returns the passages that are closest
            in meaning, with the page they came from.
          </p>
        </div>
      </header>

      <div className="search-layout">
        <form className="search-console" onSubmit={submit}>
          <label className="field">
            <span>Your question</span>
            <textarea
              value={query}
              onChange={(event) => setQuery(event.target.value)}
              placeholder="e.g. How does the model handle long sequences?"
              rows={3}
              required
              minLength={2}
            />
          </label>

          <div className="scope-grid">
            <label className="field">
              <span>Search in</span>
              <select
                value={scope}
                onChange={(event) => changeScope(event.target.value as ScopeMode)}
              >
                <option value="workspace">All ready documents</option>
                <option value="document">One document</option>
                <option value="collection">A collection</option>
              </select>
            </label>

            {scope === "document" ? (
              <label className="field">
                <span>Document</span>
                <select
                  value={documentId}
                  onChange={(event) => setDocumentId(event.target.value)}
                  required
                >
                  <option value="">Choose a document</option>
                  {documents.map((document) => (
                    <option key={document.id} value={document.id}>
                      {document.title}
                    </option>
                  ))}
                </select>
              </label>
            ) : null}

            {scope === "collection" ? (
              <label className="field">
                <span>Collection</span>
                <select
                  value={collectionId}
                  onChange={(event) => setCollectionId(event.target.value)}
                  required
                >
                  <option value="">Choose a collection</option>
                  {collections.map((collection) => (
                    <option key={collection.id} value={collection.id}>
                      {collection.name} ({collection.document_count})
                    </option>
                  ))}
                </select>
              </label>
            ) : null}

            <label className="field">
              <span>Passages</span>
              <select
                value={topK}
                onChange={(event) => setTopK(Number(event.target.value))}
              >
                <option value={5}>5 results</option>
                <option value={10}>10 results</option>
                <option value={20}>20 results</option>
              </select>
            </label>
          </div>

          {optionsError ? <p className="form-error" role="alert">{optionsError}</p> : null}

          <div className="search-submit-row">
            <span className="model-note">
              {meta ? `Embedded with ${meta.embedding.model}` : "Loading index details…"}
            </span>
            <button type="submit" className="button primary" disabled={loading}>
              {loading ? "Searching…" : "Search library"}
            </button>
          </div>
        </form>

        <aside className="search-aside">
          <p className="eyebrow">How ranking works</p>
          <p>
            Passages are ranked by cosine similarity between your question and
            each indexed chunk. Similarity is a retrieval score, not a promise
            that the passage contains the answer.
          </p>
          <p>
            Low-similarity passages are filtered out. If nothing clears the
            threshold, the right result is an empty list — not an invented quote.
          </p>
          {meta ? (
            <dl className="meta-list">
              <div><dt>Model</dt><dd>{meta.embedding.model}</dd></div>
              <div><dt>Dimensions</dt><dd>{meta.embedding.dimension}</dd></div>
              <div><dt>Min. similarity</dt><dd>{meta.retrieval.min_similarity}</dd></div>
              <div><dt>Chunk size</dt><dd>{meta.chunking.max_chars} chars</dd></div>
            </dl>
          ) : null}
        </aside>
      </div>

      {error ? (
        <ErrorState
          message={error}
          onRetry={() => void executeSearch(query, scope, documentId, collectionId, topK)}
        />
      ) : null}

      {loading ? (
        <div className="results-skeleton" role="status" aria-label="Searching">
          <span className="skeleton-line wide" />
          <span className="skeleton-line" />
          <span className="skeleton-line short" />
        </div>
      ) : response ? (
        <section className="results" aria-live="polite" ref={resultsRef}>
          <div className="results-heading">
            <div>
              <h2>
                {response.results.length
                  ? `${response.results.length} relevant passage${response.results.length === 1 ? "" : "s"}`
                  : "No relevant passages found"}
              </h2>
              <p className="muted small">
                {response.documents_searched} document{response.documents_searched === 1 ? "" : "s"} searched
                {response.scope !== "workspace" ? ` · ${response.scope} scope` : ""}
                {` · “${searchedQuery}”`}
              </p>
            </div>
          </div>

          {response.results.length === 0 ? (
            <div className="no-results">
              <p className="no-results-mark" aria-hidden="true">⌕</p>
              <h3>No passage was relevant enough to cite</h3>
              <p>
                The collection may not contain evidence for this question. If it
                does, try wording that appears in the paper or widen the scope.
                PaperTrail would rather return nothing than present an
                irrelevant page as proof.
              </p>
            </div>
          ) : (
            <ol className="result-list">
              {response.results.map((result, index) => (
                <li key={result.chunk_id} className="result-card">
                  <div className="result-rank">{String(index + 1).padStart(2, "0")}</div>
                  <div className="result-content">
                    <div className="result-meta">
                      <Link
                        className="result-document"
                        to={`/documents/${result.document_id}?page=${result.page_start}`}
                      >
                        {result.document_title}
                      </Link>
                      <span className="result-page">{pageLabel(result.page_start, result.page_end)}</span>
                      {result.section_heading ? (
                        <span className="result-section">{result.section_heading}</span>
                      ) : null}
                      <span className="result-score">
                        {formatSimilarity(result.similarity)} match
                      </span>
                    </div>
                    <blockquote>
                      {highlightParts(result.content, searchedQuery).map((part, partIndex) =>
                        part.match ? (
                          <mark key={partIndex}>{part.text}</mark>
                        ) : (
                          <span key={partIndex}>{part.text}</span>
                        ),
                      )}
                    </blockquote>
                    <div className="result-footer">
                      <div className="score-track" aria-hidden="true">
                        <span style={{ width: `${Math.round(result.similarity * 100)}%` }} />
                      </div>
                      <Link
                        className="button ghost small"
                        to={`/documents/${result.document_id}?page=${result.page_start}`}
                      >
                        Read on {pageLabel(result.page_start, result.page_end)} →
                      </Link>
                    </div>
                  </div>
                </li>
              ))}
            </ol>
          )}
        </section>
      ) : (
        <div className="search-intro">
          <div className="intro-rule" aria-hidden="true" />
          <p>
            Search is retrieval, not chat. You get the source passages first,
            so you can judge the evidence yourself.
          </p>
          <div className="example-queries">
            <span>Try a question like</span>
            <button
              type="button"
              onClick={() => setQuery("What problem does the proposed method solve?")}
            >
              “What problem does the proposed method solve?”
            </button>
            <button
              type="button"
              onClick={() => setQuery("What are the limitations of the evaluation?")}
            >
              “What are the limitations of the evaluation?”
            </button>
          </div>
        </div>
      )}
    </div>
  );
}
