import { useCallback, useEffect, useState } from "react";
import { ChevronLeft, ChevronRight, MessageSquare, RefreshCw } from "lucide-react";
import api from "../services/api";
import { useAuthStore } from "../store/useAuthStore";
import StatusBadge from "../components/StatusBadge";

const PAGE_SIZE = 25;

export default function SmsOutboxPage() {
  const operator = useAuthStore((state) => state.operator);
  const canDispatch = ["owner", "dispatcher"].includes(operator?.role);
  const [items, setItems] = useState([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const pageCount = Math.max(1, Math.ceil(total / PAGE_SIZE));

  const refresh = useCallback(async (showLoading = true) => {
    if (showLoading) setLoading(true);
    try {
      const { data } = await api.get("/api/sms", {
        params:{limit:PAGE_SIZE, offset:(page - 1) * PAGE_SIZE},
      });
      setItems(data.items || []);
      setTotal(data.total || 0);
      setError("");
    } catch {
      setError("Could not load SMS delivery records.");
    } finally {
      if (showLoading) setLoading(false);
    }
  }, [page]);

  useEffect(() => { refresh(); }, [refresh]);

  const start = total ? (page - 1) * PAGE_SIZE + 1 : 0;
  const end = Math.min(page * PAGE_SIZE, total);

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <p className="text-xs font-bold uppercase tracking-wider text-sky-700">Messaging operations</p>
          <h1 className="font-display mt-1 text-3xl font-extrabold">SMS outbox</h1>
          <p className="mt-2 text-sm text-muted">Delivery state for driver, shipper and load-alert messages.</p>
        </div>
        <button className="button-secondary" onClick={refresh}><RefreshCw size={15} /> Refresh</button>
      </div>
      <div className="rounded-xl border border-sky-100 bg-sky-50 p-4 text-sm leading-6 text-sky-900">
        Message bodies and full phone numbers are not shown here. Entries marked <strong>uncertain</strong> may have been accepted by Twilio. Use <strong>Check Twilio</strong> to refresh the provider status; Njira does not blindly resend ambiguous messages.
      </div>
      <section className="surface overflow-hidden">
        {loading ? <p className="p-8 text-sm text-muted">Loading SMS records…</p>
          : error ? <p role="alert" className="p-8 text-sm text-red-700">{error}</p>
          : items.length ? (
            <div className="divide-y divide-line">
              {items.map((item) => (
                <SmsOutboxItem key={item.id} item={item} onReconciled={() => refresh(false)} canDispatch={canDispatch} />
              ))}
            </div>
          ) : (
            <div className="p-12 text-center">
              <MessageSquare className="mx-auto text-muted" size={30} />
              <h2 className="mt-3 font-display text-lg font-bold">No SMS records yet</h2>
              <p className="mt-1 text-sm text-muted">Driver and shipper messages appear here after a reservation or alert.</p>
            </div>
          )}
      </section>
      {!loading && !error && total > 0 && (
        <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-line bg-white px-4 py-3">
          <p className="text-xs text-muted">Showing {start}–{end} of {total}</p>
          <div className="flex items-center gap-2">
            <button className="button-secondary" onClick={() => setPage(Math.max(1,page-1))} disabled={page<=1}>
              <ChevronLeft size={15} /> Previous
            </button>
            <span className="min-w-16 text-center text-xs font-semibold text-muted">Page {page} / {pageCount}</span>
            <button className="button-secondary" onClick={() => setPage(Math.min(pageCount,page+1))} disabled={page>=pageCount}>
              Next <ChevronRight size={15} />
            </button>
          </div>
        </div>
      )}
    </div>
  );
}


function SmsOutboxItem({ item, onReconciled, canDispatch }) {
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");

  const reconcile = async () => {
    setBusy(true);
    setMessage("");
    try {
      const { data } = await api.post(`/api/sms/${item.id}/reconcile`);
      setMessage(`Twilio reports: ${data.status.replaceAll("_", " ")}.`);
      await onReconciled();
    } catch (err) {
      setMessage(err.response?.data?.detail || "Could not reconcile this message with Twilio.");
    } finally {
      setBusy(false);
    }
  };

  return (
    <article className="flex flex-wrap items-center justify-between gap-4 p-4 sm:px-6">
      <div className="min-w-0">
        <div className="flex flex-wrap items-center gap-3">
          <StatusBadge status={item.status} />
          <span className="text-xs text-muted">Attempt {item.attempts}</span>
        </div>
        <p className="mt-2 break-all text-xs text-muted">Outbox {item.id}</p>
        <p className="mt-1 text-xs text-muted">
          {item.twilio_sid ? `Twilio SID: ${item.twilio_sid}` : "No provider SID recorded"}
        </p>
        {message && <p role="status" className="mt-2 text-xs text-muted">{message}</p>}
      </div>
      <div className="flex flex-wrap items-end justify-end gap-3">
        <div className="text-right text-xs text-muted">
          <p>Created {new Date(item.created_at).toLocaleString("en-UG", {timeZone:"Africa/Kampala"})} EAT</p>
          <p className="mt-1">
            {item.sent_at
              ? `Accepted/sent ${new Date(item.sent_at).toLocaleString("en-UG", {timeZone:"Africa/Kampala"})} EAT`
              : "Not yet confirmed sent"}
          </p>
        </div>
        {canDispatch && item.twilio_sid && (
          <button
            type="button"
            onClick={reconcile}
            disabled={busy}
            className="button-secondary disabled:opacity-60"
          >
            <RefreshCw size={14} className={busy ? "animate-spin" : ""} />
            {busy ? "Checking…" : "Check Twilio"}
          </button>
        )}
      </div>
    </article>
  );
}
