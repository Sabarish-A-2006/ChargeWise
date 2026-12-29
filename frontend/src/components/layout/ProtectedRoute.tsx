import { Navigate, useLocation } from "react-router-dom";
import type { ReactNode } from "react";
import { useAuth } from "../../contexts/AuthContext";
import { Logo } from "../brand/Logo";

export function ProtectedRoute({ children }: { children: ReactNode }) {
  const { user, loading } = useAuth();
  const location = useLocation();

  if (loading) {
    return (
      <div className="cw-ambient-bg flex min-h-screen flex-col items-center justify-center gap-4">
        <Logo size="lg" />
        <p className="text-xs tracking-wide text-[var(--cw-text-secondary)]">Verifying session...</p>
      </div>
    );
  }

  if (!user) {
    return <Navigate to="/auth" state={{ from: location.pathname }} replace />;
  }

  return <>{children}</>;
}
