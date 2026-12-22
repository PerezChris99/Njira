import { Link } from "react-router-dom";
import { Plus, RefreshCw, Truck } from "lucide-react";
import { useLoads } from "../hooks/useLoads";
import LoadCard from "../components/LoadCard";

export default function LoadBoardPage() {
  const { loads, total, loading, error, refresh } = useLoads();
  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div><p className="text-xs font-bold uppercase tracking-wider text-sky-700">Marketplace</p><h1 className="font-display mt-1 text-3xl font-extrabold">Load board</h1><p className="mt-2 text-sm text-muted">Live supply available to the Njira voice agent.</p></div>
        <div className="flex gap-2"><button className="button-secondary" onClick={refresh}><RefreshCw size={15} /> Refresh</button><Link to="/loads/new" className="button-primary"><Plus size={16} /> Post a load</Link></div>
      </div>
      <div className="flex items-center justify-between rounded-2xl border border-line bg-white px-4 py-3 text-sm"><span className="text-muted">Marketplace records</span><strong className="font-display text-lg">{total}</strong></div>
      {loading ? <p className="py-10 text-center text-sm text-muted">Loading the load board…</p> : error ? <p role="alert" className="rounded-xl bg-red-50 p-4 text-sm text-red-700">{error}</p> :
        loads.length ? <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">{loads.map((load) => <LoadCard key={load.id} load={load} />)}</div> :
          <div className="surface p-12 text-center"><Truck className="mx-auto text-muted" size={32} /><h2 className="font-display mt-4 text-xl font-extrabold">The board is empty</h2><p className="mt-2 text-sm text-muted">A shipper can add the first load in a few minutes.</p><Link to="/loads/new" className="button-primary mt-5">Post a load</Link></div>}
    </div>
  );
}
