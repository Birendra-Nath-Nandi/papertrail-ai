import { useCallback, useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";

import { ErrorState, LoadingState } from "../components/AsyncState";
import { StatusBadge } from "../components/StatusBadge";
import { useAuth } from "../context/AuthContext";
import { api } from "../services/api";
import type { CollectionDetail, DocumentSummary } from "../types/api";
import { errorMessage, formatDate } from "../utils/format";

export function CollectionPage() {
  const { id } = useParams();
  const { token } = useAuth();
  const navigate = useNavigate();
  const [collection, setCollection] = useState<CollectionDetail | null>(null);
  const [available, setAvailable] = useState<DocumentSummary[]>([]);
  const [selected, setSelected] = useState<string[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const load = useCallback(async () => {
    if (!token || !id) return;
    setLoading(true);
    setError(null);
    try {
      const [detail, readyDocuments] = await Promise.all([
        api.collections.get(token, id),
        api.allReadyDocuments(token),
      ]);
      setCollection(detail);
      const memberIds = new Set(detail.documents.map((document) => document.id));
      setAvailable(readyDocuments.filter((document) => !memberIds.has(document.id)));
    } catch (caught) {
      setError(errorMessage(caught));
    } finally {
      setLoading(false);
    }
  }, [token, id]);

  useEffect(() => {
    void load();
  }, [load]);

  async function addSelected(event: React.FormEvent) {
    event.preventDefault();
    if (!token || !id || selected.length === 0) return;
    setBusy(true);
    setActionError(null);
    try {
      await api.collections.addDocuments(token, id, selected);
      setSelected([]);
      await load();
    } catch (caught) {
      setActionError(errorMessage(caught));
    } finally {
      setBusy(false);
    }
  }

  async function removeDocument(documentId: string) {
    if (!token || !id) return;
    setBusy(true);
    setActionError(null);
    try {
      await api.collections.removeDocument(token, id, documentId);
      await load();
    } catch (caught) {
      setActionError(errorMessage(caught));
    } finally {
      setBusy(false);
    }
  }

  async function deleteCollection() {
    if (!token || !id || !collection) return;
    if (!window.confirm(`Delete the collection ${collection.name}? The PDFs themselves are kept.`)) return;
    setBusy(true);
    setActionError(null);
    try {
      await api.collections.remove(token, id);
      navigate("/", { replace: true });
    } catch (caught) {
      setActionError(errorMessage(caught));
      setBusy(false);
    }
  }

  if (loading) return <LoadingState label="Opening the collection…" />;
  if (error || !collection) {
    return <ErrorState message={error ?? "Collection not found."} onRetry={() => void load()} />;
  }

  return (
    <div className="collection-page">
      <nav className="breadcrumb" aria-label="Breadcrumb">
        <Link to="/">Library</Link>
        <span aria-hidden="true">/</span>
        <span>{collection.name}</span>
      </nav>

      <header className="page-heading">
        <div>
          <p className="eyebrow">Collection</p>
          <h1>{collection.name}</h1>
          <p className="page-subtitle">
            {collection.description || "A focused set of documents for one line of inquiry."}
          </p>
          <p className="muted small">
            {collection.document_count} document{collection.document_count === 1 ? "" : "s"} ·
            created {formatDate(collection.created_at)}
          </p>
        </div>
        <div className="heading-actions">
          <Link className="button secondary" to={`/ask?collection=${collection.id}`}>
            Ask this collection
          </Link>
          <button
            type="button"
            className="button ghost danger-text"
            onClick={() => void deleteCollection()}
            disabled={busy}
          >
            Delete collection
          </button>
        </div>
      </header>

      {actionError ? <p className="form-error" role="alert">{actionError}</p> : null}

      <div className="collection-layout">
        <section className="documents-panel" aria-label="Documents in this collection">
          <h2>Documents</h2>
          {collection.documents.length === 0 ? (
            <p className="rail-empty">
              This collection is empty. Add a ready document from your library below.
            </p>
          ) : (
            <ul className="collection-doc-list">
              {collection.documents.map((document) => (
                <li key={document.id}>
                  <div className="collection-doc-main">
                    <Link to={`/documents/${document.id}`}>{document.title}</Link>
                    <span className="muted small">
                      {document.page_count ?? "?"} pages · added {formatDate(document.created_at)}
                    </span>
                  </div>
                  <StatusBadge status={document.processing_status} />
                  <button
                    type="button"
                    className="button ghost small"
                    onClick={() => void removeDocument(document.id)}
                    disabled={busy}
                  >
                    Remove
                  </button>
                </li>
              ))}
            </ul>
          )}
        </section>

        <aside className="collection-add">
          <h2>Add documents</h2>
          <p className="muted small">Only indexed, ready PDFs can be added.</p>
          {available.length === 0 ? (
            <p className="rail-empty">
              Every ready document is already in this collection.
            </p>
          ) : (
            <form className="stack" onSubmit={addSelected}>
              <label className="field">
                <span>Choose one or more</span>
                <select
                  multiple
                  size={Math.min(8, available.length)}
                  value={selected}
                  onChange={(event) =>
                    setSelected(Array.from(event.target.selectedOptions, (option) => option.value))
                  }
                >
                  {available.map((document) => (
                    <option key={document.id} value={document.id}>
                      {document.title}
                    </option>
                  ))}
                </select>
              </label>
              <button
                type="submit"
                className="button primary"
                disabled={busy || selected.length === 0}
              >
                Add to collection
              </button>
            </form>
          )}
        </aside>
      </div>
    </div>
  );
}
