import { useRef, useState } from "react";

import { Icon } from "./Icon";
import { api, ApiError } from "../services/api";
import type { DocumentRecord } from "../types/api";
import { errorMessage } from "../utils/format";

interface UploadPanelProps {
  token: string;
  maxSizeMb: number;
  maxPages: number;
  onUploaded: (document: DocumentRecord) => void;
  onClose: () => void;
}

export function UploadPanel({ token, maxSizeMb, maxPages, onUploaded, onClose }: UploadPanelProps) {
  const inputRef = useRef<HTMLInputElement>(null);
  const [file, setFile] = useState<File | null>(null);
  const [title, setTitle] = useState("");
  const [titleTouched, setTitleTouched] = useState(false);
  const [dragging, setDragging] = useState(false);
  const [progress, setProgress] = useState(0);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  function chooseFile(candidate: File | undefined) {
    if (!candidate) return;
    setError(null);
    if (!candidate.name.toLowerCase().endsWith(".pdf")) {
      setError("Please choose a PDF file.");
      return;
    }
    if (candidate.size > maxSizeMb * 1024 * 1024) {
      setError(`That file is larger than the ${maxSizeMb} MB limit.`);
      return;
    }
    setFile(candidate);
    if (!titleTouched) {
      setTitle(candidate.name.replace(/\.pdf$/i, "").replace(/[-_]+/g, " "));
    }
  }

  async function upload() {
    if (!file) return;
    setBusy(true);
    setError(null);
    setProgress(0);
    try {
      // Let the backend derive a properly cased title when the reader keeps
      // the filename default. Only send a title the reader actually edited.
      const document = await api.documents.upload(
        token,
        file,
        titleTouched ? title : "",
        setProgress,
      );
      onUploaded(document);
      setFile(null);
      setTitle("");
      setTitleTouched(false);
      setProgress(0);
    } catch (caught) {
      setError(caught instanceof ApiError ? caught.message : errorMessage(caught));
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="upload-panel" aria-label="Upload a PDF">
      <div className="upload-heading">
        <div>
          <p className="eyebrow">
            <span className="eyebrow-dot" /> Add to your library
          </p>
          <h2>Upload a research PDF</h2>
          <p className="muted small">
            PaperTrail reads every page, builds a study guide, and makes the paper
            answerable with citations.
          </p>
        </div>
        <button
          type="button"
          className="icon-button"
          aria-label="Close upload panel"
          onClick={onClose}
          disabled={busy}
        >
          <Icon name="close" size={17} />
        </button>
      </div>

      <div
        className={`dropzone${dragging ? " dragging" : ""}${file ? " has-file" : ""}`}
        onDragOver={(event) => { event.preventDefault(); setDragging(true); }}
        onDragLeave={() => setDragging(false)}
        onDrop={(event) => {
          event.preventDefault();
          setDragging(false);
          chooseFile(event.dataTransfer.files[0]);
        }}
        onClick={() => inputRef.current?.click()}
        onKeyDown={(event) => {
          if (event.key === "Enter" || event.key === " ") inputRef.current?.click();
        }}
        role="button"
        tabIndex={0}
      >
        <input
          ref={inputRef}
          type="file"
          accept="application/pdf,.pdf"
          hidden
          onChange={(event) => chooseFile(event.target.files?.[0])}
        />
        {file ? (
          <>
            <span className="file-mark" aria-hidden="true">PDF</span>
            <div>
              <strong>{file.name}</strong>
              <p className="muted">{(file.size / 1024 / 1024).toFixed(2)} MB · ready to upload</p>
            </div>
          </>
        ) : (
          <>
            <span className="upload-glyph" aria-hidden="true">
              <Icon name="upload" size={20} />
            </span>
            <div>
              <strong>Drop a PDF here, or browse</strong>
              <p className="muted">
                Text-based PDFs only · up to {maxSizeMb} MB · {maxPages} pages
              </p>
            </div>
          </>
        )}
      </div>

      <label className="field">
        <span>Title (optional)</span>
        <input
          value={title}
          onChange={(event) => {
            setTitle(event.target.value);
            setTitleTouched(true);
          }}
          placeholder="Defaults to the filename"
          disabled={busy}
        />
      </label>

      {busy ? (
        <div className="upload-progress" role="status">
          <div className="progress-track">
            <div className="progress-fill" style={{ width: `${Math.max(progress, 4)}%` }} />
          </div>
          <span>
            {progress < 100
              ? `Uploading ${progress}%`
              : "Extracting pages and indexing passages for cited answers…"}
          </span>
        </div>
      ) : null}

      {error ? <p className="form-error" role="alert">{error}</p> : null}

      <div className="upload-actions">
        <button type="button" className="button secondary" onClick={onClose} disabled={busy}>
          Cancel
        </button>
        <button
          type="button"
          className="button primary"
          onClick={upload}
          disabled={!file || busy}
        >
          {busy ? "Processing…" : "Upload and index"}
        </button>
      </div>
    </section>
  );
}
