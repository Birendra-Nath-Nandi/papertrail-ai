import { Navigate, Outlet, useLocation } from "react-router-dom";

import { useAuth } from "../context/AuthContext";

export function ProtectedRoute() {
  const { token, initialising } = useAuth();
  const location = useLocation();

  if (initialising) {
    return (
      <div className="app-loading" role="status">
        <span className="spinner" aria-hidden="true" />
        <p>Opening your reading room…</p>
      </div>
    );
  }

  if (!token) {
    return <Navigate to="/login" replace state={{ from: location.pathname + location.search }} />;
  }
  return <Outlet />;
}
