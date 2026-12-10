import { useCallback, useEffect, useMemo, useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";

import { EmptyState, ErrorState, LoadingState } from "../components/AsyncState";
import { Icon } from "../components/Icon";
import { StatusBadge } from "../components/StatusBadge";
import { UploadPanel } from "../components/UploadPanel";
import { useAuth } from "../context/AuthContext";
import { api } from "../services/api";
import type { Collection, DocumentRecord, Meta } from "../types/api";
import { errorMessage, formatBytes, formatDate } from "../utils/format";

const PAGE_SIZE = 20;

export function LibraryPage() {
  const { token } = useAuth();
  const navigate = useNavigate();
  const [searchParams, setSearchParams] = useSearchParams();
  const [documents, setDocuments] = useState<DocumentRecord[]>([]);
  const [total, setTotal] = useState(0);
  const [collections, setCollections] = useState<Collection[]>([]);
  const [meta, setMeta] = useState<Meta | null>(null);
  const [query, setQuery] = useState("");
  const [status, setStatus] = useState("");
  const [offset, setOffset] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [newCollection, setNewCollection] = useState("");
  const [creatingCollection, setCreatingCollection] = useState(false);
  const [actionError, setActionError] = useState<string | null>(null);

  const uploadOpen = searchParams.get("upload") === "1";

  const setUploadOpen = useCallback(
    (open: boolean) => {
      const next = new URLSearchParams(searchParams);
      if (open) next.set("upload", "1");
      else next.delete("upload");
      setSearchParams(next, { replace: true });
    },
    [searchParams, setSearchParams],
  );

  const load = useCallback(async () => {
    if (!token) return;
    setLoading(true);
    setError(null);
    try {
      const [docs, collectionList] = await Promise.all([
        api.documents.list(token, {
          q: query.trim() || undefined,
          status: status || undefined,
          limit: PAGE_SIZE,
          offset,
        }),
        api.collections.list(token),
      ]);
      setDocuments(docs.items);
      setTotal(docs.total);
      setCollections(collectionList);
    } catch (caught) {
      setError(errorMessage(caught));
    } finally {
      setLoading(false);
    }
  }, [token, query, status, offset]);

  useEffect(() => {
    const timer = window.setTimeout(() => { void load(); }, query ? 250 : 0);
    return () => window.clearTimeout(timer);
  }, [load, query]);

  useEffect(() => {
    api.meta().then(setMeta).catch(() => setMeta(null));
  }, []);

  const summary = useMemo(() => {
    const ready = documents.filter((item) => item.processing_status === "ready").length;
    const failed = documents.filter((item) => item.processing_status === "failed").length;
    return { ready, failed };
  }, [documents]);

  async function removeDocument(document: DocumentRecord) {
    if (!token) return;
    const confirmed = window.confirm(
      `Delete ${document.title} and all of its extracted text? This cannot be undone.`,
    );
    if (!confirmed) return;
    setActionError(null);
    try {
      await api.documents.remove(token, document.id);
      setDocuments((current) => current.filter((item) => item.id !== document.id));
      setTotal((current) => Math.max(0, current - 1));
      setCollections(await api.collections.list(token));
    } catch (caught) {
      setActionError(errorMessage(caught));
    }
  }

  async function reprocessDocument(document: DocumentRecord) {
    if (!token) return;
    setActionError(null);
    try {
      const updated = await api.documents.reprocess(token, document.id);
      setDocuments((current) => current.map((item) => (item.id === updated.id ? updated : item)));
    } catch (caught) {
      setActionError(errorMessage(caught));
    }
  }

  async function createCollection(event: React.FormEvent) {
    event.preventDefault();
    if (!token || !newCollection.trim()) return;
    setCreatingCollection(true);
    setActionError(null);
    try {
      const created = await api.collections.create(token, newCollection.trim());
      setCollections((current) => [created, ...current]);
      setNewCollection("");
    } catch (caught) {
      setActionError(errorMessage(caught));
    } finally {
      setCreatingCollection(false);
    }
  }

  function handleUploaded(document: DocumentRecord) {
    setUploadOpen(false);
    navigate(`/documents/${document.id}`);
  }

  if (!token) return null;

  const isEmptyLibrary = !query && !status && documents.length === 0 && !loading;

  return (
    <div className="library-page">
      <header className="page-heading">
        <div>
          <p className="eyebrow">
            <span className="eyebrow-dot" /> Your reading room
          </p>
          <h1>Library</h1>
          <p className="page-subtitle">
            Every PDF here is fully readable by PaperTrail: it can summarize it,
            pull out key questions, and answer anything with page-level citations.
          </p>
        </div>
        <div className="heading-actions">
          <Link className="button secondary" to="/ask">
            <Icon name="sparkles" size={16} />
            Ask your library
          </Link>
          <button
            type="button"
            className="button primary"
            onClick={() => setUploadOpen(!uploadOpen)}
          >
            <Icon name="upload" size={16} />
            {uploadOpen ? "Close upload" : "Upload PDF"}
          </button>
        </div>
      </header>

      {uploadOpen ? (
        <UploadPanel
          token={token}
          maxSizeMb={meta?.upload_limits.max_size_mb ?? 25}
          maxPages={meta?.upload_limits.max_pages ?? 300}
          onUploaded={handleUploaded}
          onClose={() => setUploadOpen(false)}
        />
      ) : null}

      {isEmptyLibrary ? (
        <section className="library-empty">
          <div className="library-empty-copy">
            <span className="empty-panel-icon">
              <Icon name="book" size={24} />
            </span>
            <h2>Add your first paper</h2>
            <p>
              Upload a research PDF and PaperTrail will do the reading for you: it
              extracts every page, writes a summary, drafts the questions the paper
              answers, and grounds every later answer in a page you can check.
            </p>
            <button
              type="button"
              className="button primary"
              onClick={() => setUploadOpen(true)}
            >
              <Icon name="upload" size={16} />
              Upload a PDF
            </button>
          </div>
          <ol className="library-steps">
            <li>
              <span className="step-number">1</span>
              <div>
                <strong>Extract</strong>
                <p>Every page's text is pulled out of the PDF, page by page.</p>
              </div>
            </li>
            <li>
              <span className="step-number">2</span>
              <div>
                <strong>Index</strong>
                <p>Passages are embedded so questions can find the right pages.</p>
              </div>
            </li>
            <li>
              <span className="step-number">3</span>
              <div>
                <strong>Study guide</strong>
                <p>A summary, key points, and key questions appear automatically.</p>
              </div>
            </li>
            <li>
              <span className="step-number">4</span>
              <div>
                <strong>Ask</strong>
                <p>Ask anything; answers cite the exact page they came from.</p>
              </div>
            </li>
          </ol>
        </section>
      ) : (
        <>
          <section className="stats" aria-label="Library summary">
            <div className="stat">
              <span className="stat-value">{total}</span>
              <span className="stat-label">
                documents{query || status ? " matching" : ""}
              </span>
            </div>
            <div className="stat">
              <span className="stat-value">{summary.ready}</span>
              <span className="stat-label">ready to ask</span>
            </div>
            <div className="stat">
              <span className="stat-value">{summary.failed}</span>
              <span className="stat-label">need attention</span>
            </div>
            <div className="stat">
              <span className="stat-value">{collections.length}</span>
              <span className="stat-label">collections</span>
            </div>
          </section>

          <div className="library-grid">
            <section className="documents-panel" aria-label="Documents">
              <div className="toolbar">
                <label className="search-field">
                  <span className="search-icon" aria-hidden="true">
                    ⌕
                  </span>
                  <input
                    value={query}
                    onChange={(event) => {
                      setQuery(event.target.value);
                      setOffset(0);
                    }}
                    placeholder="Filter by title or filename"
                    aria-label="Filter documents"
                  />
                </label>
                <select
                  value={status}
                  onChange={(event) => {
                    setStatus(event.target.value);
                    setOffset(0);
                  }}
                  aria-label="Filter by processing status"
                >
                  <option value="">All statuses</option>
                  <option value="ready">Ready</option>
                  <option value="processing">Processing</option>
                  <option value="failed">Failed</option>
                </select>
              </div>

              {actionError ? (
                <p className="form-error" role="alert">
                  {actionError}
                </p>
              ) : null}

              {loading ? (
                <LoadingState label="Gathering your documents…" />
              ) : error ? (
                <ErrorState message={error} onRetry={() => void load()} />
              ) : documents.length === 0 ? (
                <EmptyState title="No documents match that filter">
                  <p>Try a different search or clear the status filter.</p>
                </EmptyState>
              ) : (
                <div className="document-list">
                  <div className="document-list-head" aria-hidden="true">
                    <span>Document</span>
                    <span>Status</span>
                    <span>Pages</span>
                    <span>Added</span>
                    <span />
                  </div>
                  {documents.map((document) => (
                    <article key={document.id} className="document-row">
                      <div className="document-main">
                        <Link to={`/documents/${document.id}`} className="document-title">
                          {document.title}
                        </Link>
                        <span className="document-filename">
                          {document.original_filename} · {formatBytes(document.file_size_bytes)}
                        </span>
                        {document.processing_status === "failed" && document.processing_error ? (
                          <span className="document-error">{document.processing_error}</span>
                        ) : null}
                      </div>
                      <div>
                        <StatusBadge status={document.processing_status} />
                      </div>
                      <div className="document-pages">{document.page_count ?? "—"}</div>
                      <div className="document-date">{formatDate(document.created_at)}</div>
                      <div className="document-actions">
                        {document.processing_status === "ready" ? (
                          <Link
                            className="button ghost small"
                            to={`/documents/${document.id}`}
                          >
                            Study guide
                          </Link>
                        ) : null}
                        {document.processing_status === "failed" ? (
                          <button
                            type="button"
                            className="button ghost small"
                            onClick={() => void reprocessDocument(document)}
                          >
                            Retry
                          </button>
                        ) : null}
                        <button
                          type="button"
                          className="button ghost small danger-text"
                          onClick={() => void removeDocument(document)}
                          aria-label={`Delete ${document.title}`}
                        >
                          <Icon name="trash" size={15} />
                        </button>
                      </div>
                    </article>
                  ))}
                </div>
              )}

              {total > PAGE_SIZE ? (
                <div className="pagination">
                  <button
                    type="button"
                    className="button ghost small"
                    disabled={offset === 0}
                    onClick={() => setOffset(Math.max(0, offset - PAGE_SIZE))}
                  >
                    <Icon name="arrow-left" size={14} /> Previous
                  </button>
                  <span className="muted small">
                    {offset + 1}–{Math.min(offset + PAGE_SIZE, total)} of {total}
                  </span>
                  <button
                    type="button"
                    className="button ghost small"
                    disabled={offset + PAGE_SIZE >= total}
                    onClick={() => setOffset(offset + PAGE_SIZE)}
                  >
                    Next <Icon name="arrow-right" size={14} />
                  </button>
                </div>
              ) : null}
            </section>

            <aside className="collections-rail" aria-label="Collections">
              <div className="rail-heading">
                <h2>Collections</h2>
                <span className="muted small">Group papers by project</span>
              </div>

              <form className="inline-form" onSubmit={createCollection}>
                <input
                  value={newCollection}
                  onChange={(event) => setNewCollection(event.target.value)}
                  placeholder="New collection name"
                  aria-label="New collection name"
                  maxLength={200}
                />
                <button
                  type="submit"
                  className="button secondary small"
                  disabled={creatingCollection || !newCollection.trim()}
                >
                  Add
                </button>
              </form>

              {collections.length === 0 ? (
                <p className="rail-empty">
                  No collections yet. Create one to keep project papers together.
                </p>
              ) : (
                <ul className="collection-list">
                  {collections.map((collection) => (
                    <li key={collection.id}>
                      <Link to={`/collections/${collection.id}`}>
                        <span className="collection-name">{collection.name}</span>
                        <span className="collection-count">{collection.document_count}</span>
                      </Link>
                    </li>
                  ))}
                </ul>
              )}

              <div className="rail-tip">
                <p className="eyebrow">Why page citations?</p>
                <p>
                  A citation is only useful if you can verify it. PaperTrail keeps each
                  PDF's page boundaries so every sentence in an answer can be traced
                  back to the page it was taken from.
                </p>
              </div>
            </aside>
          </div>
        </>
      )}
    </div>
  );
}
