import { useCallback, useEffect, useMemo, useState } from "react";
import { Link, useParams, useSearchParams } from "react-router-dom";

import { ErrorState, LoadingState } from "../components/AsyncState";
import { DocumentAsk } from "../components/DocumentAsk";
import { Icon } from "../components/Icon";
import { StatusBadge } from "../components/StatusBadge";
import { StudyGuide } from "../components/StudyGuide";
import { useAuth } from "../context/AuthContext";
import { api } from "../services/api";
import type { DocumentRecord, PageText } from "../types/api";
import { errorMessage, formatBytes, formatDate } from "../utils/format";

type Tab = "guide" | "ask" | "reading";

export function DocumentPage() {
  const { id } = useParams();
  const { token } = useAuth();
  const [searchParams, setSearchParams] = useSearchParams();
  const [document, setDocument] = useState<DocumentRecord | null>(null);
  const [pages, setPages] = useState<PageText[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [actionError, setActionError] = useState<string | null>(null);

  const questionParam = searchParams.get("q") ?? "";
  const requestedTab = searchParams.get("tab");
  const tab: Tab =
    questionParam
      ? "ask"
      : requestedTab === "reading" || requestedTab === "ask"
        ? requestedTab
        : "guide";

  const load = useCallback(async () => {
    if (!token || !id) return;
    setLoading(true);
    setError(null);
    try {
      const [metadata, pagesResponse] = await Promise.all([
        api.documents.get(token, id),
        api.documents.pages(token, id),
      ]);
      setDocument(metadata);
      setPages(pagesResponse.pages);
    } catch (caught) {
      setError(errorMessage(caught));
    } finally {
      setLoading(false);
    }
  }, [token, id]);

  useEffect(() => {
    void load();
  }, [load]);

  const requestedPage = Number(searchParams.get("page"));
  const activePage = useMemo(() => {
    if (pages.length === 0) return 1;
    if (Number.isInteger(requestedPage) && requestedPage >= 1 && requestedPage <= pages.length) {
      return requestedPage;
    }
    return 1;
  }, [pages.length, requestedPage]);

  const page = pages.find((item) => item.page_number === activePage);
  const paragraphs = useMemo(
    () => (page?.text ?? "").split(/\n{2,}/).filter((part) => part.trim()),
    [page],
  );

  function updateParams(changes: Record<string, string | null>) {
    const next = new URLSearchParams(searchParams);
    Object.entries(changes).forEach(([key, value]) => {
      if (value === null) next.delete(key);
      else next.set(key, value);
    });
    setSearchParams(next, { replace: true });
  }

  function selectTab(next: Tab) {
    updateParams({ tab: next, q: null });
  }

  function goToPage(pageNumber: number) {
    updateParams({ page: String(pageNumber), tab: "reading" });
  }

  async function openPdf() {
    if (!token || !document) return;
    setActionError(null);
    setBusy(true);
    try {
      await api.documents.download(token, document.id, document.original_filename);
    } catch (caught) {
      setActionError(errorMessage(caught));
    } finally {
      setBusy(false);
    }
  }

  async function reprocess() {
    if (!token || !document) return;
    setActionError(null);
    setBusy(true);
    try {
      const updated = await api.documents.reprocess(token, document.id);
      setDocument(updated);
      await load();
    } catch (caught) {
      setActionError(errorMessage(caught));
    } finally {
      setBusy(false);
    }
  }

  if (loading) return <LoadingState label="Reading the document…" />;
  if (error || !document) {
    return <ErrorState message={error ?? "Document not found."} onRetry={() => void load()} />;
  }

  const failed = document.processing_status === "failed";

  return (
    <div className="document-page">
      <nav className="breadcrumb" aria-label="Breadcrumb">
        <Link to="/">Library</Link>
        <span aria-hidden="true">/</span>
        <span>{document.title}</span>
      </nav>

      <header className="document-header">
        <div className="document-header-main">
          <div className="title-with-badge">
            <h1>{document.title}</h1>
            <StatusBadge status={document.processing_status} />
          </div>
          <p className="document-meta">
            {document.original_filename} · {formatBytes(document.file_size_bytes)}
            {document.page_count ? ` · ${document.page_count} pages` : ""} · added{" "}
            {formatDate(document.created_at)}
          </p>
        </div>
        <div className="heading-actions">
          <Link className="button secondary" to={`/ask?doc=${document.id}`}>
            <Icon name="sparkles" size={16} />
            Ask this paper
          </Link>
          <button
            type="button"
            className="button ghost"
            onClick={() => void openPdf()}
            disabled={busy}
          >
            {busy ? "Preparing…" : "Download PDF"}
          </button>
        </div>
      </header>

      {actionError ? <p className="form-error" role="alert">{actionError}</p> : null}

      {failed ? (
        <div className="document-failure" role="alert" style={{ marginTop: "1.4rem" }}>
          <p className="eyebrow">Extraction failed</p>
          <h2>This PDF could not be indexed</h2>
          <p>{document.processing_error ?? "The file could not be processed."}</p>
          <p className="muted small">
            Text-based PDFs work best. Scanned pages need OCR, which is not enabled in
            this build. Retry after replacing the file, or try another paper.
          </p>
          <button
            type="button"
            className="button secondary"
            onClick={() => void reprocess()}
            disabled={busy}
          >
            Retry extraction
          </button>
        </div>
      ) : (
        <>
          <div className="study-tabs" role="tablist" aria-label="Document views">
            <button
              type="button"
              role="tab"
              aria-selected={tab === "guide"}
              className={`study-tab${tab === "guide" ? " active" : ""}`}
              onClick={() => selectTab("guide")}
            >
              <Icon name="sparkles" size={15} /> Study guide
            </button>
            <button
              type="button"
              role="tab"
              aria-selected={tab === "ask"}
              className={`study-tab${tab === "ask" ? " active" : ""}`}
              onClick={() => selectTab("ask")}
            >
              <Icon name="search" size={15} /> Ask
            </button>
            <button
              type="button"
              role="tab"
              aria-selected={tab === "reading"}
              className={`study-tab${tab === "reading" ? " active" : ""}`}
              onClick={() => selectTab("reading")}
            >
              <Icon name="book" size={15} /> Extracted text
            </button>
          </div>

          {tab === "guide" ? (
            <StudyGuide key={document.id} document={document} />
          ) : tab === "ask" ? (
            <DocumentAsk
              key={document.id}
              documentId={document.id}
              documentTitle={document.title}
              initialQuestion={questionParam || undefined}
            />
          ) : (
            <div className="reader-layout">
              <aside className="page-rail" aria-label="Pages">
                <div className="rail-heading compact">
                  <h2>Pages</h2>
                  <span className="muted small">{pages.length} extracted</span>
                </div>
                <ol className="page-list">
                  {pages.map((item) => (
                    <li key={item.page_number}>
                      <button
                        type="button"
                        className={item.page_number === activePage ? "page-button active" : "page-button"}
                        onClick={() => goToPage(item.page_number)}
                        aria-current={item.page_number === activePage ? "page" : undefined}
                      >
                        <span>{item.page_number}</span>
                        <small>{item.text.slice(0, 48).trim() || "No text"}</small>
                      </button>
                    </li>
                  ))}
                </ol>
              </aside>

              <section className="page-reader" aria-label={`Page ${activePage}`}>
                <div className="reader-toolbar">
                  <span className="eyebrow">
                    <span className="eyebrow-dot" /> Extracted text
                  </span>
                  <div className="page-stepper">
                    <button
                      type="button"
                      className="button ghost small"
                      onClick={() => goToPage(Math.max(1, activePage - 1))}
                      disabled={activePage <= 1}
                    >
                      <Icon name="arrow-left" size={14} /> Previous
                    </button>
                    <span>
                      Page {activePage} of {pages.length}
                    </span>
                    <button
                      type="button"
                      className="button ghost small"
                      onClick={() => goToPage(Math.min(pages.length, activePage + 1))}
                      disabled={activePage >= pages.length}
                    >
                      Next <Icon name="arrow-right" size={14} />
                    </button>
                  </div>
                </div>

                <article className="paper-sheet">
                  <header className="paper-sheet-head">
                    <span className="paper-page-number">{activePage}</span>
                    <span className="paper-rule" aria-hidden="true" />
                    <span className="paper-source">{document.original_filename}</span>
                  </header>
                  {paragraphs.length ? (
                    paragraphs.map((paragraph, index) => (
                      <p key={`${activePage}-${index}`}>{paragraph}</p>
                    ))
                  ) : (
                    <p className="muted">No extractable text was found on this page.</p>
                  )}
                </article>

                <div className="reader-hint">
                  <p>
                    Citation sent you to this page? The passage is shown exactly as it
                    was extracted, so you can check the claim against the original text.
                  </p>
                  <Link className="button secondary small" to={`/ask?doc=${document.id}`}>
                    <Icon name="sparkles" size={15} /> Ask about this page set
                  </Link>
                </div>
              </section>
            </div>
          )}
        </>
      )}
    </div>
  );
}
