import { Link } from "react-router-dom";
import { ChevronLeft, ChevronRight, Plus, RefreshCw, Truck } from "lucide-react";
import { useLoads } from "../hooks/useLoads";
import LoadCard from "../components/LoadCard";
import { useAuthStore } from "../store/useAuthStore";

export default function LoadBoardPage() {
  const { loads, total, page, setPage, pageCount, pageSize, loading, error, refresh } = useLoads();
  const operator = useAuthStore((state) => state.operator);
  const canDispatch = ["owner", "dispatcher"].includes(operator?.role);
  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div><p className="text-xs font-bold uppercase tracking-wider text-sky-700">Marketplace</p><h1 className="font-display mt-1 text-3xl font-extrabold">Load board</h1><p className="mt-2 text-sm text-muted">Live supply available to the Njira voice agent.</p></div>
        <div className="flex gap-2"><button className="button-secondary" onClick={refresh}><RefreshCw size={15} /> Refresh</button>{canDispatch && <Link to="/loads/new" className="button-primary"><Plus size={16} /> Post a load</Link>}</div>
      </div>
      <div className="flex items-center justify-between rounded-2xl border border-line bg-white px-4 py-3 text-sm"><span className="text-muted">Marketplace records</span><strong className="font-display text-lg">{total}</strong></div>
      {loading ? <p className="py-10 text-center text-sm text-muted">Loading the load board…</p> : error ? <p role="alert" className="rounded-xl bg-red-50 p-4 text-sm text-red-700">{error}</p> :
        loads.length ? <>
          <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">{loads.map((load) => <LoadCard key={load.id} load={load} onUpdated={refresh} canDispatch={canDispatch} />)}</div>
          <Pagination page={page} pageCount={pageCount} pageSize={pageSize} total={total} onPage={setPage} />
        </> :
          <div className="surface p-12 text-center"><Truck className="mx-auto text-muted" size={32} /><h2 className="font-display mt-4 text-xl font-extrabold">The board is empty</h2><p className="mt-2 text-sm text-muted">A shipper can add the first load in a few minutes.</p>{canDispatch && <Link to="/loads/new" className="button-primary mt-5">Post a load</Link>}</div>}
    </div>
  );
}

function Pagination({ page, pageCount, pageSize, total, onPage }) {
  const start = total ? ((page - 1) * pageSize) + 1 : 0;
  const end = Math.min(page * pageSize, total);
  return (
    <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-line bg-white px-4 py-3">
      <p className="text-xs text-muted">Showing {start}–{end} of {total}</p>
      <div className="flex items-center gap-2">
        <button className="button-secondary" onClick={() => onPage(Math.max(1, page - 1))} disabled={page <= 1}><ChevronLeft size={15} /> Previous</button>
        <span className="min-w-16 text-center text-xs font-semibold text-muted">Page {page} / {pageCount}</span>
        <button className="button-secondary" onClick={() => onPage(Math.min(pageCount, page + 1))} disabled={page >= pageCount}>Next <ChevronRight size={15} /></button>
      </div>
    </div>
  );
}
