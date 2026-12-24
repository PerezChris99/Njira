import { useCallback, useEffect, useState } from "react";
import { KeyRound, RefreshCw, ShieldCheck, ShieldOff } from "lucide-react";
import api from "../services/api";
import { useAuthStore } from "../store/useAuthStore";
import { useNavigate } from "react-router-dom";

export default function SecurityPage() {
  const [status, setStatus] = useState(null);
  const [password, setPassword] = useState("");
  const [code, setCode] = useState("");
  const [enrollment, setEnrollment] = useState(null);
  const [recoveryCodes, setRecoveryCodes] = useState([]);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [reauthenticationRequired, setReauthenticationRequired] = useState(false);
  const logout = useAuthStore((state) => state.logout);
  const navigate = useNavigate();

  const refresh = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const response = await api.get("/api/auth/mfa");
      setStatus(response.data);
    } catch (err) {
      setError(err.response?.data?.detail || "Could not load account security status.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => { void refresh(); }, [refresh]);

  const beginEnrollment = async (event) => {
    event.preventDefault();
    setSaving(true);
    setError("");
    setNotice("");
    try {
      const response = await api.post("/api/auth/mfa/enroll", { password });
      setEnrollment(response.data);
      setPassword("");
      setCode("");
      setNotice("Authenticator enrollment started. It expires in ten minutes.");
      await refresh();
    } catch (err) {
      setError(err.response?.data?.detail || "Could not start MFA enrollment.");
    } finally {
      setSaving(false);
    }
  };

  const confirmEnrollment = async (event) => {
    event.preventDefault();
    setSaving(true);
    setError("");
    setNotice("");
    try {
      const response = await api.post("/api/auth/mfa/confirm", { code: code.trim() });
      setRecoveryCodes(response.data.recovery_codes || []);
      setEnrollment(null);
      setCode("");
      setStatus({ enabled: true, recovery_codes_remaining: (response.data.recovery_codes || []).length });
      setReauthenticationRequired(true);
      setNotice("MFA is enabled. Save the recovery codes; they will not be shown again, then sign in again.");
    } catch (err) {
      setError(err.response?.data?.detail || "Could not verify the authenticator code.");
    } finally {
      setSaving(false);
    }
  };

  const disableMfa = async (event) => {
    event.preventDefault();
    const accepted = window.confirm("Disable authenticator MFA for this account?");
    if (!accepted) return;
    setSaving(true);
    setError("");
    setNotice("");
    try {
      await api.post("/api/auth/mfa/disable", {
        password,
        code: code.trim(),
      });
      setPassword("");
      setCode("");
      setEnrollment(null);
      setRecoveryCodes([]);
      setNotice("MFA has been disabled. Sign in again to continue.");
      logout();
      navigate("/login", { replace: true });
    } catch (err) {
      setError(err.response?.data?.detail || "Could not disable MFA.");
    } finally {
      setSaving(false);
    }
  };

  const copyCodes = async () => {
    try {
      await navigator.clipboard.writeText(recoveryCodes.join("\n"));
      setNotice("Recovery codes copied. Store them somewhere private.");
    } catch {
      setError("Clipboard access failed. Select and copy the recovery codes manually.");
    }
  };

  return (
    <div className="mx-auto max-w-3xl space-y-6">
      <header>
        <p className="text-xs font-bold uppercase tracking-wider text-sky-700">Account security</p>
        <h1 className="font-display mt-1 text-3xl font-extrabold">Authenticator MFA</h1>
        <p className="mt-2 text-sm text-muted">Add a time-based authenticator as a second sign-in factor, with one-use recovery codes.</p>
      </header>

      {error && <p role="alert" className="rounded-xl bg-red-50 p-3 text-sm text-red-700">{error}</p>}
      {notice && <p role="status" className="rounded-xl bg-emerald-50 p-3 text-sm text-emerald-800">{notice}</p>}

      <section className="surface p-5 sm:p-6">
        <div className="flex items-center gap-3">
          {status?.enabled ? <ShieldCheck className="text-emerald-700" size={25}/> : <ShieldOff className="text-amber-700" size={25}/>}
          <div>
            <h2 className="font-display text-lg font-extrabold">{loading ? "Checking status…" : status?.enabled ? "MFA enabled" : "MFA not enabled"}</h2>
            <p className="text-xs text-muted">
              {status?.enabled
                ? String(status.recovery_codes_remaining) + " recovery codes remain."
                : "Your account currently uses password-only sign-in."}
              {status?.required_by_policy && <span className="mt-1 block text-emerald-700">Required by your deployment's access policy.</span>}
            </p>
          </div>
          <button type="button" onClick={refresh} disabled={loading} className="button-secondary ml-auto"><RefreshCw size={14}/></button>
        </div>
      </section>

      {reauthenticationRequired && status?.enabled && (
        <section className="surface p-5 sm:p-6">
          <p className="text-sm leading-6 text-muted">This was a restricted enrollment session. After saving your recovery codes, sign in again with your authenticator code to unlock the operator workspace.</p>
          <button type="button" onClick={() => { logout(); navigate("/login", { replace: true }); }} className="button-primary mt-3">I saved my recovery codes — sign in again</button>
        </section>
      )}

      {recoveryCodes.length > 0 && (
        <section className="surface space-y-3 border border-amber-300 p-5 sm:p-6">
          <h2 className="font-display text-lg font-extrabold">Save your recovery codes</h2>
          <p className="text-sm text-muted">Each code works once. Store them in a password manager or another secure place. Njira stores only their hashes and cannot show them again.</p>
          <div className="grid grid-cols-2 gap-2 rounded-xl bg-gray-50 p-4 sm:grid-cols-5">
            {recoveryCodes.map(item => <code key={item} className="text-center text-sm font-bold">{item}</code>)}
          </div>
          <button type="button" onClick={copyCodes} className="button-secondary">Copy recovery codes</button>
        </section>
      )}

      {!status?.enabled && !enrollment && (
        <section className="surface space-y-4 p-5 sm:p-6">
          <h2 className="font-display text-lg font-extrabold">Set up an authenticator</h2>
          <p className="text-sm leading-6 text-muted">Use an authenticator app that supports standard TOTP accounts. Re-enter your current password to begin enrollment. The setup secret expires after ten minutes.</p>
          <form onSubmit={beginEnrollment} className="space-y-3">
            <label className="block text-sm font-semibold">Current password
              <input className="field mt-1" type="password" autoComplete="current-password" required maxLength={200} value={password} onChange={event=>setPassword(event.target.value)}/>
            </label>
            <button type="submit" disabled={saving || loading} className="button-primary disabled:opacity-60">{saving ? "Starting…" : "Start MFA enrollment"}</button>
          </form>
        </section>
      )}

      {enrollment && (
        <section className="surface space-y-4 p-5 sm:p-6">
          <h2 className="font-display text-lg font-extrabold">Add Njira to your authenticator</h2>
          <p className="text-sm leading-6 text-muted">Add this account manually using the secret below, or use the provisioning URI if your authenticator supports it. The secret is shown only during this enrollment.</p>
          <div>
            <p className="text-xs font-semibold text-muted">Account secret</p>
            <code className="mt-1 block break-all rounded-xl bg-gray-50 p-3 text-sm font-bold">{enrollment.secret}</code>
          </div>
          <div>
            <p className="text-xs font-semibold text-muted">Provisioning URI</p>
            <code className="mt-1 block break-all rounded-xl bg-gray-50 p-3 text-xs">{enrollment.provisioning_uri}</code>
          </div>
          <p className="text-xs text-amber-800">Expires: {new Date(enrollment.expires_at).toLocaleString("en-UG", { timeZone: "Africa/Kampala" })} EAT.</p>
          <form onSubmit={confirmEnrollment} className="space-y-3">
            <label className="block text-sm font-semibold">Six-digit authenticator code
              <input className="field mt-1" required minLength={6} maxLength={6} inputMode="numeric" autoComplete="one-time-code" value={code} onChange={event=>setCode(event.target.value.replace(/\D/g,""))}/>
            </label>
            <button type="submit" disabled={saving} className="button-primary disabled:opacity-60">{saving ? "Verifying…" : "Confirm and enable MFA"}</button>
          </form>
        </section>
      )}

      {status?.enabled && !reauthenticationRequired && !status?.required_by_policy && (
        <section className="surface space-y-4 p-5 sm:p-6">
          <div className="flex items-center gap-3"><KeyRound className="text-sky-700"/><h2 className="font-display text-lg font-extrabold">Disable MFA</h2></div>
          <p className="text-sm text-muted">Disabling MFA requires your password and a current authenticator or unused recovery code.</p>
          <form onSubmit={disableMfa} className="space-y-3">
            <label className="block text-sm font-semibold">Current password
              <input className="field mt-1" type="password" required maxLength={200} autoComplete="current-password" value={password} onChange={event=>setPassword(event.target.value)}/>
            </label>
            <label className="block text-sm font-semibold">Authenticator or recovery code
              <input className="field mt-1" required minLength={6} maxLength={32} autoComplete="one-time-code" value={code} onChange={event=>setCode(event.target.value)}/>
            </label>
            <button type="submit" disabled={saving} className="button-secondary disabled:opacity-60">{saving ? "Disabling…" : "Disable MFA"}</button>
          </form>
        </section>
      )}
    </div>
  );
}
