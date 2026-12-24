import { useCallback, useEffect, useState } from "react";
import { Activity, AlertTriangle, CheckCircle2, RefreshCw, ShieldAlert } from "lucide-react";
import api from "../services/api";

const metricLabels = {
  pending_sms: "SMS waiting",
  pending_sms_over_five_minutes: "SMS older than five minutes",
  failed_sms: "SMS delivery failures",
  uncertain_sms: "SMS needing provider reconciliation",
  stale_reservation_holds: "Expired holds awaiting release",
  open_disputes: "Open reservation disputes",
  calls_over_ten_minutes: "Calls over ten minutes",
};

const severityStyles = {
  critical: "border-red-200 bg-red-50 text-red-800",
  warning: "border-amber-200 bg-amber-50 text-amber-900",
};

export default function OperationsPage() {
  const [snapshot, setSnapshot] = useState(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);

  const refresh = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const response = await api.get("/api/operations/health");
      setSnapshot(response.data);
    } catch (err) {
      setError(err.response?.data?.detail || "Could not load operations health.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => { void refresh(); }, [refresh]);

  const status = snapshot?.status || "unknown";
  const statusTone = status === "critical"
    ? "text-red-700"
    : status === "degraded"
      ? "text-amber-700"
      : "text-emerald-700";

  return (
    <div className="space-y-6">
      <header className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <p className="text-xs font-bold uppercase tracking-wider text-sky-700">Operations</p>
          <h1 className="font-display mt-1 text-3xl font-extrabold">System health</h1>
          <p className="mt-2 text-sm text-muted">Operational exceptions from Njira's database-backed workflows.</p>
        </div>
        <button type="button" onClick={refresh} disabled={loading} className="button-secondary disabled:opacity-60">
          <RefreshCw size={15} className={loading ? "animate-spin" : ""}/> Refresh
        </button>
      </header>

      {error && <p role="alert" className="rounded-xl bg-red-50 p-3 text-sm text-red-700">{error}</p>}
      {loading && !snapshot ? <p className="py-10 text-sm text-muted">Loading operations health…</p> : snapshot && (
        <>
          <section className="surface flex flex-wrap items-center justify-between gap-4 p-5">
            <div className="flex items-center gap-3">
              {status === "healthy" ? <CheckCircle2 className="text-emerald-700" size={24}/> :
                status === "critical" ? <ShieldAlert className="text-red-700" size={24}/> :
                  <AlertTriangle className="text-amber-700" size={24}/>}
              <div>
                <p className="text-xs text-muted">Current status</p>
                <p className={"font-display text-2xl font-extrabold capitalize " + statusTone}>{status}</p>
              </div>
            </div>
            <p className="text-xs text-muted">
              Updated {new Date(snapshot.generated_at).toLocaleString("en-UG", { timeZone: "Africa/Kampala" })} EAT
            </p>
          </section>

          <section className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
            {Object.entries(metricLabels).map(([key, label]) => (
              <article key={key} className="surface p-4">
                <p className="text-xs text-muted">{label}</p>
                <p className="font-display mt-2 text-2xl font-extrabold tabular-nums">{snapshot.metrics?.[key] ?? 0}</p>
              </article>
            ))}
          </section>

          <section className="surface overflow-hidden">
            <div className="flex items-center gap-3 border-b border-line p-5">
              <Activity className="text-sky-700"/>
              <div>
                <h2 className="font-display text-lg font-extrabold">Actionable alerts</h2>
                <p className="text-xs text-muted">Counts only; no driver or shipper contact details are exposed here.</p>
              </div>
            </div>
            {!snapshot.alerts?.length ? (
              <div className="p-8 text-center">
                <CheckCircle2 className="mx-auto text-emerald-700" size={28}/>
                <p className="mt-3 text-sm font-semibold">No active operational alerts</p>
                <p className="mt-1 text-xs text-muted">The monitored queues and exception states are within their thresholds.</p>
              </div>
            ) : (
              <div className="divide-y divide-line">
                {snapshot.alerts.map(alert => (
                  <article key={alert.code} className="flex flex-wrap items-start justify-between gap-3 p-4 sm:px-5">
                    <div className="min-w-0">
                      <div className="flex flex-wrap items-center gap-2">
                        <span className={"rounded-full border px-2.5 py-1 text-[10px] font-bold uppercase " + (severityStyles[alert.severity] || "")}>
                          {alert.severity}
                        </span>
                        <span className="text-sm font-semibold">{alert.code.replaceAll("_", " ")}</span>
                      </div>
                      <p className="mt-2 text-sm text-muted">{alert.message}</p>
                    </div>
                    <span className="font-display text-2xl font-extrabold tabular-nums">{alert.count}</span>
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
