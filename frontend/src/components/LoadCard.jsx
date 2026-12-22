import { ArrowUpRight, MapPin, Package, Weight } from "lucide-react";
import StatusBadge from "./StatusBadge";

const dateFormat = new Intl.DateTimeFormat("en-UG", {
  day:"numeric", month:"short", hour:"2-digit", minute:"2-digit", timeZone:"Africa/Kampala",
});

export default function LoadCard({ load }) {
  return (
    <article className="rounded-2xl border border-line bg-white p-4 transition hover:-translate-y-0.5 hover:shadow-soft">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div><div className="flex items-center gap-2 text-xs text-muted"><Package size={14} />{load.cargo}</div>
          <h3 className="mt-2 font-display text-lg font-bold">{load.origin} <span className="text-sky-500">→</span> {load.destination}</h3>
        </div>
        <StatusBadge status={load.status} />
      </div>
      <div className="mt-4 grid grid-cols-2 gap-3 text-sm">
        <div className="flex items-center gap-2 text-muted"><Weight size={15} />{Number(load.weight_tonnes).toLocaleString()} tonnes</div>
        <div className="flex items-center gap-2 text-muted"><MapPin size={15} />{dateFormat.format(new Date(load.pickup_date))} EAT</div>
      </div>
      <div className="mt-4 flex items-end justify-between border-t border-dashed border-line pt-3">
        <div><p className="text-[11px] text-muted">Offered price</p><p className="font-display text-lg font-extrabold">{Number(load.price).toLocaleString()} <span className="text-xs font-semibold text-muted">{load.currency}</span></p></div>
        <span className="text-[11px] text-muted">ID {load.id.slice(0,8)} <ArrowUpRight className="inline" size={12} /></span>
      </div>
    </article>
  );
}
