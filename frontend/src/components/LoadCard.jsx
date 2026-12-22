import { useEffect, useState } from "react";
import { ArrowUpRight, MapPin, Package, Weight } from "lucide-react";
import api from "../services/api";
import StatusBadge from "./StatusBadge";

const dateFormat = new Intl.DateTimeFormat("en-UG", {
  day:"numeric", month:"short", hour:"2-digit", minute:"2-digit", timeZone:"Africa/Kampala",
});

export default function LoadCard({ load, onUpdated }) {
  const [currentLoad, setCurrentLoad] = useState(load);
  const [busy, setBusy] = useState("");
  const [error, setError] = useState("");

  useEffect(() => setCurrentLoad(load), [load]);

  const confirmReservation = async () => {
    setBusy("confirm");
    setError("");
    try {
      const { data } = await api.post(`/api/loads/${currentLoad.id}/confirm`);
      setCurrentLoad(data);
      await onUpdated?.();
    } catch (err) {
      setError(err.response?.data?.detail || "The reservation could not be confirmed.");
    } finally {
      setBusy("");
    }
  };

  const cancelListing = async () => {
    const hasReservation = ["reserved", "confirmed"].includes(currentLoad.status);
    const prompt = hasReservation
      ? "Cancel this booking? Njira will queue a cancellation notice for the driver and shipper."
      : "Cancel this open load? It will no longer be offered to drivers.";
    if (!window.confirm(prompt)) return;

    setBusy("cancel");
    setError("");
    try {
      const { data } = await api.post(`/api/loads/${currentLoad.id}/cancel`);
      setCurrentLoad(data);
      await onUpdated?.();
    } catch (err) {
      setError(err.response?.data?.detail || "The load could not be cancelled.");
    } finally {
      setBusy("");
    }
  };

  return (
    <article className="rounded-2xl border border-line bg-white p-4 transition hover:-translate-y-0.5 hover:shadow-soft">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div><div className="flex items-center gap-2 text-xs text-muted"><Package size={14} />{currentLoad.cargo}</div>
          <h3 className="mt-2 font-display text-lg font-bold">{currentLoad.origin} <span className="text-sky-500">→</span> {currentLoad.destination}</h3>
        </div>
        <StatusBadge status={currentLoad.status} />
      </div>
      <div className="mt-4 grid grid-cols-2 gap-3 text-sm">
        <div className="flex items-center gap-2 text-muted"><Weight size={15} />{Number(currentLoad.weight_tonnes).toLocaleString()} tonnes</div>
        <div className="flex items-center gap-2 text-muted"><MapPin size={15} />{dateFormat.format(new Date(currentLoad.pickup_date))} EAT</div>
      </div>
      <div className="mt-4 flex items-end justify-between border-t border-dashed border-line pt-3">
        <div><p className="text-[11px] text-muted">Offered price</p><p className="font-display text-lg font-extrabold">{Number(currentLoad.price).toLocaleString()} <span className="text-xs font-semibold text-muted">{currentLoad.currency}</span></p></div>
        <span className="text-[11px] text-muted">ID {currentLoad.id.slice(0,8)} <ArrowUpRight className="inline" size={12} /></span>
      </div>
      {error && <p role="alert" className="mt-3 rounded-lg bg-red-50 p-2 text-xs text-red-700">{error}</p>}
      {currentLoad.status === "reserved" && (
        <button
          type="button"
          onClick={confirmReservation}
          disabled={Boolean(busy)}
          className="button-primary mt-4 w-full justify-center disabled:opacity-60"
        >
          {busy === "confirm" ? "Confirming…" : "Confirm reservation"}
        </button>
      )}
      {["open", "reserved", "confirmed"].includes(currentLoad.status) && (
        <button
          type="button"
          onClick={cancelListing}
          disabled={Boolean(busy)}
          className="button-secondary mt-2 w-full justify-center disabled:opacity-60"
        >
          {busy === "cancel" ? "Cancelling…" : "Cancel load"}
        </button>
      )}
    </article>
  );
}
