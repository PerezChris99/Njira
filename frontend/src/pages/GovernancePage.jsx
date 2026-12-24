import { useCallback, useEffect, useState } from "react";
import { Download, FileClock, RefreshCw, ShieldCheck, UserCheck } from "lucide-react";
import api from "../services/api";
import { useAuthStore } from "../store/useAuthStore";

export default function GovernancePage() {
  const [audit, setAudit] = useState([]);
  const [consents, setConsents] = useState([]);
  const [requests, setRequests] = useState([]);
  const [phone, setPhone] = useState("");
  const [requestType, setRequestType] = useState("access");
  const [channel, setChannel] = useState("operator");
  const [requestNotes, setRequestNotes] = useState("");
  const [creating, setCreating] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const operator = useAuthStore((state) => state.operator);
  const isOwner = operator?.role === "owner";

  const refresh = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const [auditResponse, consentResponse, privacyResponse] = await Promise.all([
        api.get("/api/audit?limit=50"),
        api.get("/api/consent-events?limit=50"),
        api.get("/api/privacy/requests?limit=50"),
      ]);
      setAudit(auditResponse.data.items || []);
      setConsents(consentResponse.data.items || []);
      setRequests(privacyResponse.data.items || []);
    } catch (err) {
      setError(err.response?.data?.detail || "Could not load governance evidence.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => { void refresh(); }, [refresh]);

  const createRequest = async (event) => {
    event.preventDefault();
    setCreating(true);
    setError("");
    setNotice("");
    try {
      await api.post("/api/privacy/requests", {
        subject_phone: phone.trim(),
        request_type: requestType,
        channel,
        requester_notes: requestNotes.trim() || null,
      });
      setPhone("");
      setRequestNotes("");
      setNotice("Privacy request recorded.");
      await refresh();
    } catch (err) {
      setError(err.response?.data?.detail || "Could not record privacy request.");
    } finally {
      setCreating(false);
    }
  };

  const verify = async (item) => {
    const method = window.prompt(
      "Verification method: government_id, verified_callback, in_person, known_contact, or other"
    );
    if (method === null) return;
    const normalizedMethod = method.trim().toLowerCase();
    const allowedMethods = ["government_id", "verified_callback", "in_person", "known_contact", "other"];
    if (!allowedMethods.includes(normalizedMethod)) {
      setError("Choose one of the listed verification methods.");
      return;
    }
    const evidenceReference = window.prompt(
      "Enter a non-sensitive evidence reference (do not enter a full ID number or secret)."
    );
    if (evidenceReference === null) return;
    if (evidenceReference.trim().length < 3) {
      setError("An evidence reference of at least three characters is required.");
      return;
    }
    setError("");
    setNotice("");
    try {
      await api.post(`/api/privacy/requests/${item.id}/verify`, {
        verification_method: normalizedMethod,
        evidence_reference: evidenceReference.trim(),
      });
      setNotice("Identity verification evidence recorded.");
      await refresh();
    } catch (err) {
      setError(err.response?.data?.detail || "Could not verify the requester.");
    }
  };

  const exportData = async (item) => {
    setError("");
    setNotice("");
    try {
      const { data } = await api.get(`/api/privacy/requests/${item.id}/export`);
      const blob = new Blob([JSON.stringify(data, null, 2)], { type: "application/json" });
      const url = URL.createObjectURL(blob);
      const anchor = document.createElement("a");
      anchor.href = url;
      anchor.download = `njira-subject-export-${item.id}.json`;
      document.body.appendChild(anchor);
      anchor.click();
      anchor.remove();
      URL.revokeObjectURL(url);
      setNotice("Verified subject data export generated.");
      await refresh();
    } catch (err) {
      setError(err.response?.data?.detail || "Could not export subject data.");
    }
  };

  const eraseData = async (item) => {
    const confirmed = window.confirm(
      "Redact this person's identifiers from closed Njira records? Active or disputed freight records block this operation. A STOP suppression record may be retained."
    );
    if (!confirmed) return;
    setError("");
    setNotice("");
    try {
      const { data } = await api.post(`/api/privacy/requests/${item.id}/erase`);
      setNotice(
        `Erasure completed. Redacted ${Object.values(data.redacted_record_counts || {}).reduce((a, b) => a + b, 0)} record rows.`
      );
      await refresh();
    } catch (err) {
      setError(err.response?.data?.detail || "Could not process this erasure request.");
    }
  };

  const closeRequest = async (item, status) => {
    const notes = window.prompt("Enter the decision explanation (minimum 5 characters):");
    if (notes === null) return;
    if (notes.trim().length < 5) {
      setError("Decision notes must contain at least five characters.");
      return;
    }
    try {
      await api.patch(`/api/privacy/requests/${item.id}`, { status, decision_notes: notes.trim() });
      setNotice("Privacy request updated.");
      await refresh();
    } catch (err) {
      setError(err.response?.data?.detail || "Could not update privacy request.");
    }
  };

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
      {notice && <p role="status" className="rounded-xl bg-emerald-50 p-3 text-sm text-emerald-800">{notice}</p>}
      {loading ? <p className="py-10 text-sm text-muted">Loading evidence…</p> : (
        <>
          <section className="surface overflow-hidden">
            <div className="flex items-center justify-between border-b border-line p-5"><div className="flex items-center gap-3"><UserCheck className="text-sky-700"/><h2 className="font-display text-lg font-extrabold">Privacy requests</h2></div><span className="text-xs text-muted">{requests.length} recent cases</span></div>
            {isOwner && (
              <form onSubmit={createRequest} className="grid gap-3 border-b border-line bg-gray-50 p-4 sm:grid-cols-2">
                <label className="text-xs font-semibold">Subject phone (E.164)
                  <input className="field mt-1" required value={phone} onChange={e=>setPhone(e.target.value)} placeholder="+256700000000"/>
                </label>
                <label className="text-xs font-semibold">Request type
                  <select className="field mt-1" value={requestType} onChange={e=>setRequestType(e.target.value)}>
                    <option value="access">Access / data export</option><option value="erasure">Erasure</option><option value="correction">Correction</option><option value="objection">Objection</option>
                  </select>
                </label>
                <label className="text-xs font-semibold">Received through
                  <select className="field mt-1" value={channel} onChange={e=>setChannel(e.target.value)}>
                    <option value="operator">Operator</option><option value="web">Web</option><option value="voice">Voice</option><option value="sms">SMS</option><option value="email">Email</option>
                  </select>
                </label>
                <label className="text-xs font-semibold">Request notes
                  <input className="field mt-1" value={requestNotes} onChange={e=>setRequestNotes(e.target.value)} maxLength={2000} placeholder="Optional summary"/>
                </label>
                <div className="sm:col-span-2"><button disabled={creating} className="button-primary disabled:opacity-60">{creating ? "Recording…" : "Record privacy request"}</button></div>
              </form>
            )}
            {requests.length === 0 ? <p className="p-5 text-sm text-muted">No privacy requests have been recorded.</p> : (
              <div className="divide-y divide-line">
                {requests.map(item=>(
                  <article key={item.id} className="flex flex-wrap items-center justify-between gap-3 p-4 sm:px-5">
                    <div className="min-w-0">
                      <div className="flex flex-wrap items-center gap-2"><span className="text-sm font-semibold">{item.request_type} · {item.subject_phone || "Redacted"}</span><span className="rounded-full bg-gray-100 px-2 py-1 text-[10px] font-bold uppercase text-gray-700">{item.status.replaceAll("_"," ")}</span></div>
                      <p className="mt-1 text-[11px] text-muted">Received {new Date(item.created_at).toLocaleString("en-UG",{timeZone:"Africa/Kampala"})} EAT · {item.channel}</p>
                      {item.identity_verified_at && <p className="mt-1 text-[11px] text-emerald-700">Identity verified by {item.identity_verification_method} · evidence {item.identity_verification_reference}</p>}
                      {item.suppression_record_retained && <p className="mt-1 text-[11px] text-amber-700">STOP suppression record retained</p>}
                      {item.decision_notes && <p className="mt-1 text-xs text-muted">{item.decision_notes}</p>}
                    </div>
                    <div className="flex flex-wrap gap-2">
                      {isOwner && !item.identity_verified_at && item.status!=="fulfilled" && item.status!=="rejected" && <button type="button" onClick={()=>verify(item)} className="button-secondary !px-2.5 !py-2 text-xs">Verify identity</button>}
                      {["owner","auditor"].includes(operator?.role) && item.request_type==="access" && item.identity_verified_at && item.status!=="fulfilled" && item.status!=="rejected" && <button type="button" onClick={()=>exportData(item)} className="button-secondary !px-2.5 !py-2 text-xs"><Download size={13}/> Export</button>}
                      {isOwner && item.request_type==="erasure" && item.identity_verified_at && item.status!=="fulfilled" && item.status!=="rejected" && <button type="button" onClick={()=>eraseData(item)} className="button-secondary !px-2.5 !py-2 text-xs">Process erasure</button>}
                      {isOwner && item.identity_verified_at && ["correction","objection"].includes(item.request_type) && !["fulfilled","rejected"].includes(item.status) && <button type="button" onClick={()=>closeRequest(item,"fulfilled")} className="button-secondary !px-2.5 !py-2 text-xs">Mark fulfilled</button>}
                      {isOwner && !["fulfilled","rejected"].includes(item.status) && <button type="button" onClick={()=>closeRequest(item,"rejected")} className="button-secondary !px-2.5 !py-2 text-xs">Reject / close</button>}
                    </div>
                  </article>
                ))}
              </div>
            )}
          </section>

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
