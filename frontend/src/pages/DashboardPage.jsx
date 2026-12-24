import { useEffect, useState } from "react";
import { Activity, MessageSquare, PackageCheck, PhoneCall, RadioTower, Truck } from "lucide-react";
import { Link } from "react-router-dom";
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import api from "../services/api";
import { useLoads } from "../hooks/useLoads";
import { useCalls } from "../hooks/useCalls";
import { useAuthStore } from "../store/useAuthStore";
import ParallaxHero from "../components/ParallaxHero";
import LoadCard from "../components/LoadCard";
import CallRow from "../components/CallRow";

const stats = [
  {key:"loads_total",label:"Loads listed",icon:Truck},
  {key:"loads_open",label:"Open loads",icon:RadioTower},
  {key:"calls_total",label:"Driver calls",icon:PhoneCall},
  {key:"reservations_total",label:"Reservations",icon:PackageCheck},
  {key:"sms_pending",label:"SMS pending",icon:MessageSquare},
  {key:"sms_failed",label:"SMS needs review",icon:Activity},
];

export default function DashboardPage() {
  const [summary,setSummary] = useState(null);
  const [summaryError,setSummaryError] = useState("");
  const {loads,loading:loadsLoading,error:loadsError,refresh:refreshLoads} = useLoads("open");
  const {calls,loading:callsLoading,error:callsError} = useCalls();
  const operator = useAuthStore((state) => state.operator);
  const canDispatch = ["owner", "dispatcher"].includes(operator?.role);

  useEffect(() => {
    api.get("/api/dashboard/summary").then(({data}) => setSummary(data))
      .catch(() => setSummaryError("Summary is currently unavailable."));
  }, []);

  const refreshDashboard = async () => {
    await refreshLoads();
    try {
      const { data } = await api.get("/api/dashboard/summary");
      setSummary(data);
      setSummaryError("");
    } catch {
      setSummaryError("Summary is currently unavailable.");
    }
  };

  const chartData = [
    {name:"Open",value:summary?.loads_open || 0},
    {name:"Reserved",value:summary?.loads_reserved || 0},
    {name:"Confirmed",value:summary?.loads_confirmed || 0},
    {name:"Expired",value:summary?.loads_expired || 0},
    {name:"Completed",value:summary?.loads_completed || 0},
    {name:"No-show",value:summary?.loads_no_show || 0},
    {name:"Disputed",value:summary?.loads_disputed || 0},
  ];

  return (
    <div className="space-y-7">
      <ParallaxHero />
      <section className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
        {stats.map(({key,label,icon:Icon}) => (
          <article key={key} className="surface flex items-center gap-4 p-5">
            <span className="grid h-11 w-11 place-items-center rounded-2xl bg-sky-50 text-sky-700"><Icon size={19}/></span>
            <div><p className="text-xs text-muted">{label}</p><p className="font-display mt-1 text-2xl font-extrabold tabular-nums">{summary ? summary[key] : "—"}</p></div>
          </article>
        ))}
      </section>
      {summaryError && <p className="text-sm text-amber-700">{summaryError}</p>}
      <section id="marketplace" className="grid items-start gap-6 xl:grid-cols-[minmax(0,1.5fr)_minmax(320px,1fr)]">
        <div className="surface p-5 sm:p-6">
          <div className="mb-5 flex flex-wrap items-center justify-between gap-3">
            <div><p className="text-xs font-bold uppercase tracking-wider text-sky-700">Marketplace</p><h2 className="font-display mt-1 text-xl font-extrabold">Available return loads</h2></div>
            <Link to="/loads" className="text-sm font-bold text-sky-700 hover:text-sky-900">View board <span aria-hidden="true">→</span></Link>
          </div>
          {loadsLoading ? <p className="py-8 text-sm text-muted">Loading available loads…</p> : loadsError ? <p role="alert" className="py-8 text-sm text-red-700">{loadsError}</p> :
            loads.length ? <div className="grid gap-3 md:grid-cols-2">{loads.slice(0,4).map(load => <LoadCard key={load.id} load={load} onUpdated={refreshDashboard} canDispatch={canDispatch}/>)}</div> :
            <div className="rounded-2xl border border-dashed border-line bg-gray-50 p-8 text-center"><Truck className="mx-auto text-muted" size={26}/><h3 className="mt-3 font-bold">No open loads yet</h3><p className="mt-1 text-sm text-muted">Post the first return load to make it available to drivers.</p>{canDispatch && <Link to="/loads/new" className="button-primary mt-4">Post a load</Link>}</div>}
        </div>
        <aside className="surface p-5 sm:p-6">
          <div className="mb-4 flex items-center justify-between"><div><p className="text-xs font-bold uppercase tracking-wider text-sky-700">Activity</p><h2 className="font-display mt-1 text-xl font-extrabold">Recent calls</h2></div><Link to="/calls" className="text-sm font-bold text-sky-700">All calls</Link></div>
          {callsLoading ? <p className="py-8 text-sm text-muted">Loading calls…</p> : callsError ? <p role="alert" className="text-sm text-red-700">{callsError}</p> :
            calls.length ? calls.slice(0,6).map(call => <CallRow key={call.id} call={call}/>) :
            <div className="rounded-xl bg-gray-50 p-6 text-center"><PhoneCall className="mx-auto text-muted" size={23}/><p className="mt-2 text-sm font-semibold">No calls recorded</p><p className="mt-1 text-xs text-muted">Call activity appears after the first driver connects.</p></div>}
        </aside>
      </section>
      <section className="surface p-5 sm:p-6">
        <div className="mb-4 flex flex-wrap items-center justify-between gap-2"><div><p className="text-xs font-bold uppercase tracking-wider text-sky-700">Messaging operations</p><h2 className="font-display mt-1 text-xl font-extrabold">SMS delivery health</h2></div><Link to="/sms" className="text-sm font-bold text-sky-700">Open outbox</Link></div>
        <div className="grid gap-3 sm:grid-cols-3">
          <div className="rounded-xl bg-gray-50 p-4"><p className="text-xs text-muted">Pending / queued</p><p className="font-display mt-1 text-2xl font-extrabold">{summary?.sms_pending ?? "—"}</p></div>
          <div className="rounded-xl bg-gray-50 p-4"><p className="text-xs text-muted">Delivered / read</p><p className="font-display mt-1 text-2xl font-extrabold">{summary?.sms_delivered ?? "—"}</p></div>
          <div className="rounded-xl bg-gray-50 p-4"><p className="text-xs text-muted">Failed / uncertain</p><p className="font-display mt-1 text-2xl font-extrabold">{summary?.sms_failed ?? "—"}</p></div>
        </div>
      </section>
      <section className="surface p-5 sm:p-6">
        <div className="mb-4"><p className="text-xs font-bold uppercase tracking-wider text-sky-700">Marketplace pulse</p><h2 className="font-display mt-1 text-xl font-extrabold">Load status</h2><p className="mt-1 text-xs text-muted">Current totals from the live API, not a historical trend.</p></div>
        <div className="h-56 w-full"><ResponsiveContainer width="100%" height="100%">
          <BarChart data={chartData} margin={{top:5,right:12,left:-20,bottom:0}}>
            <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#E5E7EB"/>
            <XAxis dataKey="name" tickLine={false} axisLine={false} tick={{fill:"#6B7280",fontSize:12}}/>
            <YAxis allowDecimals={false} tickLine={false} axisLine={false} tick={{fill:"#6B7280",fontSize:12}}/>
            <Tooltip cursor={{fill:"#F5F5F5"}}/>
            <Bar dataKey="value" fill="#4FC3F7" radius={[7,7,0,0]} maxBarSize={54}/>
          </BarChart>
        </ResponsiveContainer></div>
      </section>
    </div>
  );
}
