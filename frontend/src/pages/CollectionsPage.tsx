import { type FormEvent, useEffect, useState } from "react";
import { Link } from "react-router-dom";

import { ErrorState, LoadingState } from "../components/AsyncState";
import { Icon } from "../components/Icon";
import { useAuth } from "../context/AuthContext";
import { api } from "../services/api";
import type { Collection } from "../types/api";
import { errorMessage, formatDate } from "../utils/format";

export function CollectionsPage() {
  const { token } = useAuth();
  const [collections, setCollections] = useState<Collection[]>([]);
  const [name, setName] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    if (!token) return;
    let active = true;
    api.collections
      .list(token)
      .then((items) => {
        if (active) setCollections(items);
      })
      .catch((caught) => {
        if (active) setError(errorMessage(caught));
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [token]);

  async function createCollection(event: FormEvent) {
    event.preventDefault();
    if (!token || !name.trim()) return;
    setBusy(true);
    setActionError(null);
    try {
      const created = await api.collections.create(token, name.trim());
      setCollections((current) => [created, ...current]);
      setName("");
    } catch (caught) {
      setActionError(errorMessage(caught));
    } finally {
      setBusy(false);
    }
  }

  if (loading) return <LoadingState label="Opening your collections…" />;
  if (error) return <ErrorState message={error} onRetry={() => window.location.reload()} />;

  return (
    <div className="collection-page collections-page">
      <nav className="breadcrumb" aria-label="Breadcrumb">
        <Link to="/">Library</Link>
        <span aria-hidden="true">/</span>
        <span>Collections</span>
      </nav>

      <header className="page-heading">
        <div>
          <p className="eyebrow">Project shelves</p>
          <h1>Collections</h1>
          <p className="page-subtitle">
            Group papers by project, course, or question. Ask across a collection
            and every answer stays inside those sources.
          </p>
        </div>
        <div className="heading-actions">
          <Link className="button secondary" to="/ask">
            <Icon name="sparkles" size={16} />
            Ask your library
          </Link>
        </div>
      </header>

      <section className="collection-create" aria-label="Create a collection">
        <form onSubmit={createCollection}>
          <label className="field">
            <span>New collection</span>
            <input
              value={name}
              onChange={(event) => setName(event.target.value)}
              placeholder="e.g. Reading group — attention"
              maxLength={120}
            />
          </label>
          <button className="button primary" type="submit" disabled={busy || !name.trim()}>
            <Icon name="plus" size={16} />
            Create collection
          </button>
        </form>
        {actionError ? <p className="form-error" role="alert">{actionError}</p> : null}
      </section>

      {collections.length === 0 ? (
        <section className="empty-panel collections-empty">
          <span className="empty-panel-icon"><Icon name="collection" size={26} /></span>
          <h2>No collections yet.</h2>
          <p>
            Collections keep related papers together. Create one above, then add
            any ready PDF from its page.
          </p>
          <Link className="button secondary" to="/?upload=1">
            <Icon name="upload" size={16} />
            Upload a paper first
          </Link>
        </section>
      ) : (
        <section className="collections-grid" aria-label="Your collections">
          {collections.map((collection) => (
            <Link
              key={collection.id}
              className="collection-card"
              to={`/collections/${collection.id}`}
            >
              <span className="collection-card-icon">
                <Icon name="collection" size={20} />
              </span>
              <span className="collection-card-body">
                <strong>{collection.name}</strong>
                <span className="collection-card-meta">
                  {`${collection.document_count} paper${collection.document_count === 1 ? "" : "s"} · created ${formatDate(collection.created_at)}`}
                </span>
                <span className="collection-card-foot">
                  {collection.document_count === 0
                    ? "Add papers to this collection"
                    : "Open collection"}
                  <Icon name="arrow-right" size={15} />
                </span>
              </span>
            </Link>
          ))}
        </section>
      )}
    </div>
  );
}