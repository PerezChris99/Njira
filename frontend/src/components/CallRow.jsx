import { PhoneCall } from "lucide-react";
import StatusBadge from "./StatusBadge";

function maskPhone(value = "") {
  if (!value || value === "unknown" || value.length < 5) return "Private caller";
  return `•••• ${value.slice(-4)}`;
}

export default function CallRow({ call }) {
  return (
    <div className="flex items-center justify-between gap-3 border-b border-line py-3 last:border-0">
      <div className="min-w-0">
        <div className="flex items-center gap-2 text-sm font-semibold"><PhoneCall size={14} className="text-sky-600" />{maskPhone(call.caller_phone)}</div>
        <p className="mt-1 truncate text-xs text-muted">{call.origin || "Origin pending"} → {call.destination || "Destination pending"}</p>
        <p className="mt-1 text-[11px] text-muted">{new Date(call.created_at).toLocaleString("en-UG", {timeZone:"Africa/Kampala"})} EAT</p>
      </div>
      <StatusBadge status={call.outcome} />
    </div>
  );
}
