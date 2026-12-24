import { Navigate } from "react-router-dom";
import { useAuthStore } from "../store/useAuthStore";

export default function ProtectedRoute({ children, roles }) {
  const token = useAuthStore((state) => state.token);
  const operator = useAuthStore((state) => state.operator);
  const initialized = useAuthStore((state) => state.initialized);

  if (!token) return <Navigate to="/login" replace />;
  if (!initialized || !operator) {
    return <main className="grid min-h-screen place-items-center text-sm text-muted">Checking operator access…</main>;
  }
  if (roles && !roles.includes(operator.role)) {
    return <main className="mx-auto max-w-xl p-10 text-center"><h1 className="font-display text-2xl font-bold">Access restricted</h1><p className="mt-2 text-sm text-muted">Your account does not have permission to open this section.</p></main>;
  }
  return children;
}
