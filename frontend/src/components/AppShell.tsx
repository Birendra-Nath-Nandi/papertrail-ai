import { NavLink, Outlet, useLocation, useNavigate } from "react-router-dom";

import { useAuth } from "../context/AuthContext";
import { Icon, type IconName } from "./Icon";

const primaryNav: Array<{ to: string; label: string; icon: IconName; end?: boolean }> = [
  { to: "/ask", label: "Ask PaperTrail", icon: "sparkles" },
  { to: "/", label: "Library", icon: "library", end: true },
  { to: "/collections", label: "Collections", icon: "collection" },
  { to: "/search", label: "Search", icon: "search" },
];

export function AppShell() {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();

  function navIsActive(item: { to: string }, isActive: boolean) {
    return isActive || (item.to === "/" && location.pathname.startsWith("/documents"));
  }

  function signOut() {
    logout();
    navigate("/login", { replace: true });
  }

  const initial = user?.email?.slice(0, 1).toUpperCase() ?? "P";

  return (
    <div className="app-frame">
      <a className="skip-link" href="#main-content">
        Skip to content
      </a>

      <aside className="sidebar">
        <div className="sidebar-top">
          <NavLink to="/" className="brand brand-on-dark" aria-label="PaperTrail AI home">
            <span className="brand-mark" aria-hidden="true">
              <span />
              <span />
              <span />
            </span>
            <span className="brand-word">
              PaperTrail <em>AI</em>
            </span>
          </NavLink>

          <button
            type="button"
            className="new-question-button"
            onClick={() => navigate("/ask?new=1")}
          >
            <Icon name="plus" size={17} />
            New question
          </button>

          <nav className="side-nav" aria-label="Main navigation">
            <p className="side-nav-label">Workspace</p>
            {primaryNav.map((item) => (
              <NavLink
                key={item.to}
                to={item.to}
                end={item.end}
                className={({ isActive }) =>
                  `side-nav-link${navIsActive(item, isActive) ? " active" : ""}`
                }
              >
                <Icon name={item.icon} size={18} />
                <span>{item.label}</span>
              </NavLink>
            ))}
            <p className="side-nav-label side-nav-label-spaced">Account</p>
            <NavLink
              to="/settings"
              className={({ isActive }) => `side-nav-link${isActive ? " active" : ""}`}
            >
              <Icon name="settings" size={18} />
              <span>Settings</span>
            </NavLink>
          </nav>
        </div>

        <div className="sidebar-bottom">
          <div className="sidebar-note">
            <span className="sidebar-note-icon">
              <Icon name="sparkles" size={15} />
            </span>
            <p>
              Every answer is built from your papers and linked back to the page it
              came from.
            </p>
          </div>
          <div className="sidebar-account">
            <span className="account-avatar" aria-hidden="true">
              {initial}
            </span>
            <span className="sidebar-account-copy">
              <span className="sidebar-account-label">Signed in</span>
              <span className="sidebar-email" title={user?.email}>
                {user?.email}
              </span>
            </span>
            <button
              type="button"
              className="icon-button on-dark"
              onClick={signOut}
              title="Sign out"
              aria-label="Sign out"
            >
              <Icon name="logout" size={17} />
            </button>
          </div>
        </div>
      </aside>

      <div className="app-content">
        <header className="mobile-header">
          <NavLink to="/" className="brand" aria-label="PaperTrail AI home">
            <span className="brand-mark" aria-hidden="true">
              <span />
              <span />
              <span />
            </span>
            <span className="brand-word">
              PaperTrail <em>AI</em>
            </span>
          </NavLink>
          <button
            type="button"
            className="mobile-ask-button"
            onClick={() => navigate("/ask?new=1")}
          >
            <Icon name="sparkles" size={16} />
            Ask
          </button>
        </header>

        <main id="main-content" className="workspace-main">
          <Outlet />
        </main>
      </div>

      <nav className="mobile-tabs" aria-label="Main navigation">
        {[
          { to: "/ask", label: "Ask", icon: "sparkles" as IconName },
          { to: "/", label: "Library", icon: "library" as IconName, end: true },
          { to: "/collections", label: "Collections", icon: "collection" as IconName },
          { to: "/search", label: "Search", icon: "search" as IconName },
          { to: "/settings", label: "Settings", icon: "settings" as IconName },
        ].map((item) => (
          <NavLink
            key={item.to}
            to={item.to}
            end={item.end}
            className={({ isActive }) =>
              `mobile-tab${navIsActive(item, isActive) ? " active" : ""}`
            }
          >
            <Icon name={item.icon} size={20} />
            <span>{item.label}</span>
          </NavLink>
        ))}
      </nav>
    </div>
  );
}
