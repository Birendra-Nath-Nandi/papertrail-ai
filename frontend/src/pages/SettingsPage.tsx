import { useEffect, useState } from "react";

import { useAuth } from "../context/AuthContext";
import { api } from "../services/api";
import type { Meta } from "../types/api";
import { errorMessage } from "../utils/format";

export function SettingsPage() {
  const { user } = useAuth();
  const [meta, setMeta] = useState<Meta | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api.meta().then(setMeta).catch((caught: unknown) => setError(errorMessage(caught)));
  }, []);

  return (
    <div className="settings-page">
      <header className="page-heading">
        <div>
          <p className="eyebrow">Workspace</p>
          <h1>Settings</h1>
          <p className="page-subtitle">
            What this deployment stores, which model indexes your documents, and
            the limits that apply to uploads.
          </p>
        </div>
      </header>

      <div className="settings-grid">
        <section className="settings-card">
          <h2>Account</h2>
          <dl className="meta-list">
            <div><dt>Email</dt><dd>{user?.email}</dd></div>
            <div><dt>User ID</dt><dd className="mono">{user?.id}</dd></div>
            <div><dt>Member since</dt><dd>{user ? new Date(user.created_at).toLocaleDateString() : "—"}</dd></div>
          </dl>
          <p className="fine-print">
            Documents and collections are scoped to this account. Requests for
            another user's document identifiers return not found.
          </p>
        </section>

        <section className="settings-card">
          <h2>Embeddings</h2>
          {meta ? (
            <>
              <dl className="meta-list">
                <div><dt>Provider</dt><dd>{meta.embedding.provider}</dd></div>
                <div><dt>Model</dt><dd>{meta.embedding.model}</dd></div>
                <div><dt>Dimensions</dt><dd>{meta.embedding.dimension}</dd></div>
                <div>
                  <dt>Where it runs</dt>
                  <dd>{meta.embedding.runs_locally ? "On this server" : "Hosted API"}</dd>
                </div>
              </dl>
              <p className="fine-print">
                Changing the embedding provider or dimension requires a matching
                database migration and reprocessing every document. Chunks from
                different models are never compared.
              </p>
            </>
          ) : (
            <p className="muted">{error ?? "Loading model details…"}</p>
          )}
        </section>

        <section className="settings-card">
          <h2>Retrieval</h2>
          {meta ? (
            <dl className="meta-list">
              <div><dt>Default passages</dt><dd>{meta.retrieval.top_k}</dd></div>
              <div><dt>Similarity floor</dt><dd>{meta.retrieval.min_similarity}</dd></div>
              <div><dt>Chunk size</dt><dd>{meta.chunking.max_chars} characters</dd></div>
              <div><dt>Chunk overlap</dt><dd>{meta.chunking.overlap_chars} characters</dd></div>
            </dl>
          ) : null}
          <p className="fine-print">
            The similarity floor is deliberately conservative. A weak match is
            dropped rather than presented as evidence.
          </p>
        </section>

        <section className="settings-card">
          <h2>Upload limits</h2>
          {meta ? (
            <dl className="meta-list">
              <div><dt>Maximum file size</dt><dd>{meta.upload_limits.max_size_mb} MB</dd></div>
              <div><dt>Maximum pages</dt><dd>{meta.upload_limits.max_pages}</dd></div>
              <div><dt>Accepted format</dt><dd>PDF with selectable text</dd></div>
            </dl>
          ) : null}
          <p className="fine-print">
            Scanned PDFs are rejected because OCR is not enabled in this build.
            Password-protected PDFs are rejected as well.
          </p>
        </section>

        <section className="settings-card ai-card">
          <h2>Answer model</h2>
          {meta ? (
            <>
              <p className="ai-status">
                <span className={`ai-dot${meta.ai.enabled ? "" : " off"}`} />
                {meta.ai.enabled
                  ? "Configured — answers and study guides use this model"
                  : "Not configured — the assistant returns source passages only"}
              </p>
              <dl className="meta-list">
                <div><dt>Provider</dt><dd>{meta.ai.provider}</dd></div>
                <div>
                  <dt>Model</dt>
                  <dd className="mono">
                    {meta.ai.model === "auto" ? "auto · fallback chain" : meta.ai.model}
                  </dd>
                </div>
                <div>
                  <dt>What leaves this server</dt>
                  <dd>
                    {meta.ai.sends_document_text
                      ? "Your question and retrieved passages; a study guide or whole-paper summary sends the paper's extracted text"
                      : "Your question only"}
                  </dd>
                </div>
              </dl>
            </>
          ) : null}
          <p className="fine-print">
            Answers are generated from retrieved passages only. Citations that do
            not match a retrieved source are stripped, and when nothing relevant is
            found the assistant says so instead of guessing. A study guide reads the
            paper's extracted text, sends it to the model up to the context limit, and
            is cached until you regenerate it. The original PDF and page images stay on
            this server.
          </p>
        </section>

        <section className="settings-card privacy-card">
          <h2>Privacy</h2>
          <p>{meta?.privacy_note ?? "Your documents are private to your account."}</p>
          <p className="fine-print">
            This is a self-hosted deployment: the operator can access the database
            and stored PDFs. Do not upload confidential material unless you trust
            the server. There is no third-party analytics script in this interface.
            Version {meta?.version ?? "0.1.0"} · environment {meta?.environment ?? "development"}
          </p>
        </section>
      </div>
    </div>
  );
}
