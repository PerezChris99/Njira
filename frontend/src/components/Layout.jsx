import { NavLink, Outlet, useNavigate } from "react-router-dom";
import {
  Activity, FileClock, Gauge, KeyRound, LayoutDashboard, LogOut, MessageSquare,
  PackagePlus, ShieldCheck, Truck, Users,
} from "lucide-react";
import { useAuthStore } from "../store/useAuthStore";
import Footer from "./Footer";

const links = [
  { to: "/dashboard", label: "Overview", icon: LayoutDashboard },
  { to: "/loads", label: "Load board", icon: Truck },
  { to: "/loads/new", label: "Post a load", icon: PackagePlus, roles: ["owner", "dispatcher"] },
  { to: "/calls", label: "Call activity", icon: Activity },
  { to: "/operations", label: "Operations health", icon: Gauge, roles: ["owner", "dispatcher", "auditor"] },
  { to: "/sms", label: "SMS outbox", icon: MessageSquare },
  { to: "/operators", label: "Operators", icon: Users, roles: ["owner"] },
  { to: "/governance", label: "Audit & consent", icon: ShieldCheck, roles: ["owner", "auditor"] },
  { to: "/security", label: "Account security", icon: KeyRound },
];

export default function Layout() {
  const logout = useAuthStore((state) => state.logout);
  const operator = useAuthStore((state) => state.operator);
  const navigate = useNavigate();
  const visibleLinks = links.filter(link => !link.roles || link.roles.includes(operator?.role));
  const handleLogout = () => { logout(); navigate("/login", { replace: true }); };

  return (
    <div className="min-h-screen bg-paper">
      <header className="sticky top-0 z-40 border-b border-line bg-white/90 backdrop-blur-xl">
        <div className="mx-auto flex max-w-[1440px] items-center justify-between px-5 py-3 sm:px-8">
          <NavLink to="/dashboard" className="flex items-center gap-3">
            <span className="grid h-10 w-10 place-items-center rounded-2xl bg-sun text-lg font-extrabold">N</span>
            <span><span className="font-display block text-lg font-extrabold tracking-tight">Njira</span><span className="block text-[11px] text-muted">The empty leg, filled.</span></span>
          </NavLink>
          <nav aria-label="Main navigation" className="hidden items-center gap-1 xl:flex">
            {visibleLinks.map(({ to, label, icon: Icon }) => (
              <NavLink key={to} to={to} className={({ isActive }) =>
                `flex items-center gap-2 rounded-xl px-3 py-2 text-sm font-semibold transition ${isActive ? "bg-sun/25 text-ink" : "text-muted hover:bg-gray-100 hover:text-ink"}`
              }><Icon size={16} />{label}</NavLink>
            ))}
          </nav>
          <div className="flex items-center gap-3">
            <div className="hidden text-right sm:block"><p className="text-xs font-semibold">{operator?.full_name}</p><p className="text-[10px] uppercase tracking-wider text-muted">{operator?.role}</p></div>
            <button onClick={handleLogout} className="inline-flex items-center gap-2 rounded-xl border border-line px-3 py-2 text-sm font-semibold text-muted hover:bg-gray-50 hover:text-ink" aria-label="Sign out">
              <LogOut size={16} /><span className="hidden sm:inline">Sign out</span>
            </button>
          </div>
        </div>
        <nav aria-label="Mobile navigation" className="flex gap-1 overflow-x-auto border-t border-line px-4 py-2 xl:hidden">
          {visibleLinks.map(({ to, label, icon: Icon }) => (
            <NavLink key={to} to={to} className={({ isActive }) =>
              `flex shrink-0 items-center gap-2 rounded-lg px-3 py-2 text-xs font-semibold ${isActive ? "bg-sun/35 text-ink" : "text-muted"}`
            }><Icon size={14} />{label}</NavLink>
          ))}
        </nav>
      </header>
      <main className="mx-auto min-h-[calc(100vh-160px)] max-w-[1440px] px-5 py-6 sm:px-8 sm:py-8"><Outlet /></main>
      <Footer />
    </div>
  );
}
