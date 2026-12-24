import { useCallback, useEffect, useState } from "react";
import { FileClock, RefreshCw, ShieldCheck } from "lucide-react";
import api from "../services/api";

export default function GovernancePage() {
  const [audit, setAudit] = useState([]);
  const [consents, setConsents] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const refresh = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const [auditResponse, consentResponse] = await Promise.all([
        api.get("/api/audit?limit=50"),
        api.get("/api/consent-events?limit=50"),
      ]);
      setAudit(auditResponse.data.items || []);
      setConsents(consentResponse.data.items || []);
    } catch (err) {
      setError(err.response?.data?.detail || "Could not load governance evidence.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => { void refresh(); }, [refresh]);

  return (
    <div className="space-y-6">
      <header className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <p className="text-xs font-bold uppercase tracking-wider text-sky-700">Governance</p>
          <h1 className="font-display mt-1 text-3xl font-extrabold">Audit and consent evidence</h1>
          <p className="mt-2 text-sm text-muted">Append-only records of operator actions and SMS permission changes.</p>
        </div>
        <button type="button" onClick={refresh} className="button-secondary"><RefreshCw size={15}/> Refresh</button>
      </header>
      {error && <p role="alert" className="rounded-xl bg-red-50 p-3 text-sm text-red-700">{error}</p>}
      {loading ? <p className="py-10 text-sm text-muted">Loading evidence…</p> : (
        <>
          <section className="surface overflow-hidden">
            <div className="flex items-center justify-between border-b border-line p-5"><div className="flex items-center gap-3"><FileClock className="text-sky-700"/><h2 className="font-display text-lg font-extrabold">Operator activity</h2></div><span className="text-xs text-muted">{audit.length} recent events</span></div>
            {audit.length === 0 ? <p className="p-5 text-sm text-muted">No audit events yet.</p> : (
              <div className="divide-y divide-line">
                {audit.map(item=>(
                  <article key={item.id} className="grid gap-2 p-4 sm:grid-cols-[180px_1fr]">
                    <div><p className="text-xs font-semibold">{new Date(item.occurred_at).toLocaleString("en-UG",{timeZone:"Africa/Kampala"})} EAT</p><p className="mt-1 break-all text-[11px] text-muted">{item.actor_email}</p></div>
                    <div className="min-w-0"><p className="text-sm font-semibold">{item.action.replaceAll("."," · ")}</p><p className="mt-1 text-xs text-muted">{item.entity_type} {item.entity_id || ""}</p><pre className="mt-2 whitespace-pre-wrap break-words rounded-lg bg-gray-50 p-2 text-[11px] text-muted">{JSON.stringify(item.details || {}, null, 2)}</pre></div>
                  </article>
                ))}
              </div>
            )}
          </section>
          <section className="surface overflow-hidden">
            <div className="flex items-center justify-between border-b border-line p-5"><div className="flex items-center gap-3"><ShieldCheck className="text-sky-700"/><h2 className="font-display text-lg font-extrabold">Consent history</h2></div><span className="text-xs text-muted">{consents.length} recent events</span></div>
            {consents.length === 0 ? <p className="p-5 text-sm text-muted">No consent events yet.</p> : (
              <div className="divide-y divide-line">
                {consents.map(item=>(
                  <article key={item.id} className="grid gap-2 p-4 sm:grid-cols-[180px_1fr]">
                    <div><p className="text-xs font-semibold">{new Date(item.occurred_at).toLocaleString("en-UG",{timeZone:"Africa/Kampala"})} EAT</p><p className="mt-1 font-mono text-xs text-muted">{item.phone}</p></div>
                    <div><div className="flex flex-wrap items-center gap-2"><span className={`rounded-full px-2.5 py-1 text-[11px] font-bold ${item.action==="granted"?"bg-emerald-50 text-emerald-800":"bg-amber-50 text-amber-800"}`}>{item.action}</span><span className="text-xs font-semibold">{item.purpose.replaceAll("_"," ")}</span><span className="text-[11px] text-muted">{item.channel} · {item.wording_version}</span></div><p className="mt-2 text-xs leading-5 text-muted">{item.wording}</p><p className="mt-1 text-[11px] text-muted">Source: {item.source_ref || "not retained"}</p></div>
                  </article>
                ))}
              </div>
            )}
          </section>
        </>
      )}
    </div>
  );
}
