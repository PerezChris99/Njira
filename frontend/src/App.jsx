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

function HomeRedirect() {
  const token = useAuthStore((state) => state.token);
  return <Navigate to={token ? "/dashboard" : "/login"} replace />;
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
        <Route path="/loads/new" element={<PostLoadPage />} />
        <Route path="/calls" element={<CallLogPage />} />
        <Route path="/sms" element={<SmsOutboxPage />} />
      </Route>
      <Route path="/privacy" element={<PrivacyPage />} />
      <Route path="/terms" element={<TermsPage />} />
      <Route path="/cookies" element={<CookiesPage />} />
      <Route path="/contact" element={<ContactPage />} />
      <Route path="*" element={<HomeRedirect />} />
    </Routes>
  );
}
