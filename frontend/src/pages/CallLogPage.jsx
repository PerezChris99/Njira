import { ChevronLeft, ChevronRight, PhoneCall, RefreshCw } from "lucide-react";
import { useCalls } from "../hooks/useCalls";
import CallRow from "../components/CallRow";

export default function CallLogPage() {
  const { calls, total, page, setPage, pageCount, pageSize, loading, error, refresh } = useCalls();
  const start = total ? ((page - 1) * pageSize) + 1 : 0;
  const end = Math.min(page * pageSize, total);
  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-4"><div><p className="text-xs font-bold uppercase tracking-wider text-sky-700">Voice activity</p><h1 className="font-display mt-1 text-3xl font-extrabold">Call log</h1><p className="mt-2 text-sm text-muted">Conversation outcomes from the live call service.</p></div><button className="button-secondary" onClick={refresh}><RefreshCw size={15} /> Refresh</button></div>
      <div className="surface p-5 sm:p-7">
        <div className="mb-4 flex items-center justify-between"><h2 className="font-display text-lg font-extrabold">Recent calls</h2><span className="rounded-full bg-sky-50 px-3 py-1 text-xs font-bold text-sky-800">{total} records</span></div>
        {loading ? <p className="py-8 text-sm text-muted">Loading call history…</p> : error ? <p role="alert" className="text-sm text-red-700">{error}</p> : calls.length ? calls.map((call) => <CallRow key={call.id} call={call} />) :
          <div className="py-12 text-center"><PhoneCall className="mx-auto text-muted" size={30} /><h3 className="mt-3 font-bold">No calls to show</h3><p className="mt-1 text-sm text-muted">The first driver call will appear here.</p></div>}
      </div>
      {!loading && !error && total > 0 && <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-line bg-white px-4 py-3">
        <p className="text-xs text-muted">Showing {start}–{end} of {total}</p>
        <div className="flex items-center gap-2">
          <button className="button-secondary" onClick={() => setPage(Math.max(1,page-1))} disabled={page<=1}><ChevronLeft size={15} /> Previous</button>
          <span className="min-w-16 text-center text-xs font-semibold text-muted">Page {page} / {pageCount}</span>
          <button className="button-secondary" onClick={() => setPage(Math.min(pageCount,page+1))} disabled={page>=pageCount}>Next <ChevronRight size={15} /></button>
        </div>
      </div>}
      <p className="text-xs text-muted">Caller numbers are masked in this view. Call transcripts are not stored.</p>
    </div>
  );
}
