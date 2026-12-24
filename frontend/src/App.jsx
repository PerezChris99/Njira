import { useEffect } from "react";
import { Navigate, Route, Routes } from "react-router-dom";
import { useAuthStore } from "./store/useAuthStore";
import Layout from "./components/Layout";
import ProtectedRoute from "./components/ProtectedRoute";
import LoginPage from "./pages/LoginPage";
import DashboardPage from "./pages/DashboardPage";
import LoadBoardPage from "./pages/LoadBoardPage";
import PostLoadPage from "./pages/PostLoadPage";
import CallLogPage from "./pages/CallLogPage";
import SmsOutboxPage from "./pages/SmsOutboxPage";
import PrivacyPage from "./pages/PrivacyPage";
import TermsPage from "./pages/TermsPage";
import CookiesPage from "./pages/CookiesPage";
import ContactPage from "./pages/ContactPage";
import OperatorsPage from "./pages/OperatorsPage";
import GovernancePage from "./pages/GovernancePage";
import OperationsPage from "./pages/OperationsPage";
import SecurityPage from "./pages/SecurityPage";

function HomeRedirect() {
  const token = useAuthStore((state) => state.token);
  const operator = useAuthStore((state) => state.operator);
  return <Navigate to={token ? (operator?.mfa_setup_only ? "/security" : "/dashboard") : "/login"} replace />;
}

export default function App() {
  const logout = useAuthStore((state) => state.logout);
  const token = useAuthStore((state) => state.token);
  const hydrate = useAuthStore((state) => state.hydrate);
  useEffect(() => {
    if (token) void hydrate();
  }, [token, hydrate]);

  useEffect(() => {
    const handleUnauthorized = () => logout();
    window.addEventListener("njira:unauthorized", handleUnauthorized);
    return () => window.removeEventListener("njira:unauthorized", handleUnauthorized);
  }, [logout]);

  return (
    <Routes>
      <Route path="/" element={<HomeRedirect />} />
      <Route path="/login" element={<LoginPage />} />
      <Route element={<ProtectedRoute><Layout /></ProtectedRoute>}>
        <Route path="/dashboard" element={<DashboardPage />} />
        <Route path="/loads" element={<LoadBoardPage />} />
        <Route path="/loads/new" element={<ProtectedRoute roles={["owner", "dispatcher"]}><PostLoadPage /></ProtectedRoute>} />
        <Route path="/calls" element={<CallLogPage />} />
        <Route path="/sms" element={<SmsOutboxPage />} />
        <Route path="/operators" element={<ProtectedRoute roles={["owner"]}><OperatorsPage /></ProtectedRoute>} />
        <Route path="/governance" element={<ProtectedRoute roles={["owner", "auditor"]}><GovernancePage /></ProtectedRoute>} />
        <Route path="/operations" element={<ProtectedRoute roles={["owner", "dispatcher", "auditor"]}><OperationsPage /></ProtectedRoute>} />
        <Route path="/security" element={<ProtectedRoute><SecurityPage /></ProtectedRoute>} />
      </Route>
      <Route path="/privacy" element={<PrivacyPage />} />
      <Route path="/terms" element={<TermsPage />} />
      <Route path="/cookies" element={<CookiesPage />} />
      <Route path="/contact" element={<ContactPage />} />
      <Route path="*" element={<HomeRedirect />} />
    </Routes>
  );
}
