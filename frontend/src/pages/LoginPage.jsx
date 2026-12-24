import { useState } from "react";
import { Navigate } from "react-router-dom";
import { ArrowRight, LockKeyhole, PhoneCall, Truck } from "lucide-react";
import { useAuthStore } from "../store/useAuthStore";

export default function LoginPage() {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [mfaCode, setMfaCode] = useState("");
  const token = useAuthStore((state) => state.token);
  const login = useAuthStore((state) => state.login);
  const loading = useAuthStore((state) => state.loading);
  const error = useAuthStore((state) => state.error);
  const mfaRequired = useAuthStore((state) => state.mfaRequired);
  const operator = useAuthStore((state) => state.operator);
  if (token) return <Navigate to={operator?.mfa_setup_only ? "/security" : "/dashboard"} replace />;

  const submit = async (event) => {
    event.preventDefault();
    await login(email.trim(), password, mfaRequired ? mfaCode.trim() : "");
  };

  return (
    <main className="grid min-h-screen bg-paper lg:grid-cols-[1.05fr_.95fr]">
      <section className="relative hidden overflow-hidden bg-[#172c3b] p-12 text-white lg:flex lg:flex-col lg:justify-between">
        <div className="absolute inset-0 opacity-35"><img src="/images/depot-dawn.svg" alt="" className="h-full w-full object-cover" /></div>
        <div className="relative z-10 flex items-center gap-3"><span className="grid h-11 w-11 place-items-center rounded-2xl bg-sun text-xl font-extrabold text-ink">N</span><span className="font-display text-xl font-extrabold">Njira</span></div>
        <div className="relative z-10 max-w-xl">
          <p className="text-xs font-bold uppercase tracking-[.2em] text-yellow-200">The empty leg, filled.</p>
          <h1 className="font-display mt-4 text-5xl font-extrabold leading-tight">A better way back.</h1>
          <p className="mt-5 max-w-md text-base leading-7 text-white/70">A voice-first return-load marketplace built around the people who move goods across East Africa.</p>
          <div className="mt-8 flex flex-wrap gap-3 text-sm text-white/80"><span className="rounded-full border border-white/20 px-4 py-2"><PhoneCall className="mr-2 inline" size={15} />Voice-first</span><span className="rounded-full border border-white/20 px-4 py-2"><Truck className="mr-2 inline" size={15} />Real loads</span></div>
        </div>
        <p className="relative z-10 text-xs text-white/50">Operator access only · Protected dashboard</p>
      </section>
      <section className="flex items-center justify-center px-5 py-12">
        <div className="w-full max-w-md">
          <div className="mb-9 lg:hidden"><span className="grid h-12 w-12 place-items-center rounded-2xl bg-sun text-xl font-extrabold">N</span><p className="font-display mt-3 text-2xl font-extrabold">Njira</p><p className="text-sm text-muted">The empty leg, filled.</p></div>
          <p className="text-xs font-bold uppercase tracking-[.18em] text-sky-700">Operator portal</p>
          <h2 className="font-display mt-2 text-3xl font-extrabold tracking-tight">Welcome back.</h2>
          <p className="mt-2 text-sm leading-6 text-muted">Sign in to manage loads and review calls.</p>
          <form onSubmit={submit} className="surface mt-8 space-y-5 p-6 sm:p-8">
            <div><label className="label" htmlFor="email">Email address</label><input id="email" type="email" autoComplete="username" required maxLength={254} value={email} onChange={(e) => setEmail(e.target.value)} className="field" placeholder="operator@example.com" /></div>
            <div><label className="label" htmlFor="password">Password</label><div className="relative"><LockKeyhole size={16} className="absolute left-3 top-1/2 -translate-y-1/2 text-muted" /><input id="password" type="password" autoComplete="current-password" required maxLength={200} value={password} onChange={(e) => setPassword(e.target.value)} className="field pl-10" placeholder="Your password" /></div></div>
            {mfaRequired && (
              <div>
                <label className="label" htmlFor="mfa-code">Authenticator or recovery code</label>
                <input id="mfa-code" type="text" autoComplete="one-time-code" inputMode="text" required maxLength={32} value={mfaCode} onChange={(event) => setMfaCode(event.target.value)} className="field" placeholder="6-digit code or recovery code" />
                <p className="mt-1 text-xs text-muted">Use one saved recovery code if you cannot access your authenticator.</p>
              </div>
            )}
            {error && <p role="alert" className="rounded-xl bg-red-50 p-3 text-sm text-red-700">{error}</p>}
            <button type="submit" disabled={loading} className="button-primary w-full disabled:cursor-not-allowed disabled:opacity-60">{loading ? "Verifying…" : mfaRequired ? "Verify and sign in" : "Sign in"} <ArrowRight size={16} /></button>
          </form>
          <p className="mt-5 text-center text-xs leading-5 text-muted">Access is provisioned by the Njira operator. No public account registration.</p>
        </div>
      </section>
    </main>
  );
}
