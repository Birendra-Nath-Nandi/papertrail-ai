import { useState } from "react";
import { Navigate, useLocation, useNavigate } from "react-router-dom";

import { useAuth } from "../context/AuthContext";
import { errorMessage } from "../utils/format";

type Mode = "login" | "register";

export function LoginPage() {
  const { token, login, register } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const [mode, setMode] = useState<Mode>("login");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const storedFrom = (location.state as { from?: string } | null)?.from;
  const destination = storedFrom && storedFrom !== "/login" ? storedFrom : "/ask";

  if (token) return <Navigate to={destination} replace />;

  async function submit(event: React.FormEvent) {
    event.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      if (mode === "login") await login(email.trim(), password);
      else await register(email.trim(), password);
      navigate(destination, { replace: true });
    } catch (caught) {
      setError(errorMessage(caught));
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="auth-page">
      <section className="auth-story" aria-label="About PaperTrail AI">
        <div className="auth-brand">
          <span className="brand-mark large" aria-hidden="true">
            <span />
            <span />
            <span />
          </span>
          <span className="brand-word">
            PaperTrail <em>AI</em>
          </span>
        </div>
        <h1>
          Read the paper.
          <br />
          Find the proof.
        </h1>
        <p className="lede">
          Upload a PDF and get what you actually need from it: a plain-language
          summary, the key points, the questions it answers, and a research desk that
          always shows you the page behind every claim.
        </p>

        <div className="citation-demo" aria-hidden="true">
          <p className="demo-kicker">From your PDF</p>
          <p className="demo-question">“What method did the authors use?”</p>
          <blockquote>
            The system couples a retriever over the document index with a language
            model that may only answer from the passages it is shown
            <span className="citation-link">1</span>.
          </blockquote>
          <div className="demo-source">
            <span className="source-dot" />
            <span>rag-survey.pdf</span>
            <span className="demo-page">p. 4</span>
            <span className="demo-score">cited</span>
          </div>
        </div>

        <ul className="auth-points">
          <li>Summary, key points, and key questions generated on upload.</li>
          <li>Every answer cites the page it was taken from.</li>
          <li>When your library lacks evidence, it says so instead of guessing.</li>
        </ul>
      </section>

      <section className="auth-panel">
        <div className="auth-card">
          <div className="mode-switch" role="tablist" aria-label="Authentication mode">
            <button
              type="button"
              className={mode === "login" ? "active" : ""}
              onClick={() => {
                setMode("login");
                setError(null);
              }}
              role="tab"
              aria-selected={mode === "login"}
            >
              Sign in
            </button>
            <button
              type="button"
              className={mode === "register" ? "active" : ""}
              onClick={() => {
                setMode("register");
                setError(null);
              }}
              role="tab"
              aria-selected={mode === "register"}
            >
              Create account
            </button>
          </div>

          <h2>{mode === "login" ? "Welcome back" : "Start your trail"}</h2>
          <p>
            {mode === "login"
              ? "Sign in to your papers and your research desk."
              : "Create a private workspace for your research PDFs."}
          </p>

          <form onSubmit={submit} className="stack">
            <label className="field">
              <span>Email</span>
              <input
                type="email"
                autoComplete="email"
                required
                value={email}
                onChange={(event) => setEmail(event.target.value)}
                placeholder="you@university.edu"
              />
            </label>
            <label className="field">
              <span>Password</span>
              <input
                type="password"
                autoComplete={mode === "login" ? "current-password" : "new-password"}
                required
                minLength={8}
                value={password}
                onChange={(event) => setPassword(event.target.value)}
                placeholder="At least 8 characters"
              />
            </label>

            {error ? (
              <p className="form-error" role="alert">
                {error}
              </p>
            ) : null}

            <button type="submit" className="button primary wide" disabled={submitting}>
              {submitting
                ? "One moment…"
                : mode === "login"
                  ? "Sign in"
                  : "Create account"}
            </button>
          </form>

          <p className="fine-print">
            Your PDFs stay in this deployment. When you ask a question, the question
            and the retrieved excerpts are sent to the configured language model to
            write the answer — never the whole library.
          </p>
        </div>
      </section>
    </div>
  );
}
