import { useEffect, useState } from "react";
import { ArrowUpRight, MapPin, Package, Weight } from "lucide-react";
import api from "../services/api";
import StatusBadge from "./StatusBadge";

const dateFormat = new Intl.DateTimeFormat("en-UG", {
  day: "numeric",
  month: "short",
  hour: "2-digit",
  minute: "2-digit",
  timeZone: "Africa/Kampala",
});

export default function LoadCard({ load, onUpdated, canDispatch = false }) {
  const [currentLoad, setCurrentLoad] = useState(load);
  const [busy, setBusy] = useState("");
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  useEffect(() => setCurrentLoad(load), [load]);

  const runAction = async (key, path, body = {}) => {
    setBusy(key);
    setError("");
    setNotice("");
    try {
      const { data } = await api.post(`/api/loads/${currentLoad.id}/${path}`, body);
      setCurrentLoad(data);
      setNotice("The reservation record was updated.");
      await onUpdated?.();
    } catch (err) {
      setError(err.response?.data?.detail || "The requested action could not be completed.");
    } finally {
      setBusy("");
    }
  };

  const confirmReservation = () => runAction("confirm", "confirm");

  const cancelListing = () => {
    const reason = window.prompt("Enter the reason for cancelling this load (minimum 5 characters):");
    if (reason === null) return;
    if (reason.trim().length < 5) {
      setError("A cancellation reason of at least five characters is required.");
      return;
    }
    const prompt = ["reserved", "confirmed"].includes(currentLoad.status)
      ? "Cancel this booking and notify the driver and shipper?"
      : "Cancel this open load?";
    if (window.confirm(prompt)) void runAction("cancel", "cancel", { reason: reason.trim() });
  };

  const complete = () => {
    if (window.confirm("Mark this confirmed reservation as completed?")) {
      void runAction("complete", "complete");
    }
  };

  const markNoShow = () => {
    const reason = window.prompt("Enter the no-show reason (minimum 5 characters):");
    if (reason === null) return;
    if (reason.trim().length < 5) {
      setError("A no-show reason of at least five characters is required.");
      return;
    }
    void runAction("no-show", "no-show", { reason: reason.trim() });
  };

  const openDispute = () => {
    const reason = window.prompt("Describe the dispute (minimum 10 characters):");
    if (reason === null) return;
    if (reason.trim().length < 10) {
      setError("A dispute reason of at least ten characters is required.");
      return;
    }
    void runAction("dispute", "dispute", { reason: reason.trim() });
  };

  const resolveDispute = () => {
    const outcome = window.prompt("Resolution outcome: type completed or cancelled");
    if (outcome === null) return;
    const normalized = outcome.trim().toLowerCase();
    if (!["completed", "cancelled"].includes(normalized)) {
      setError("Enter either completed or cancelled.");
      return;
    }
    const reason = window.prompt("Enter the resolution explanation (minimum 10 characters):");
    if (reason === null) return;
    if (reason.trim().length < 10) {
      setError("A resolution explanation of at least ten characters is required.");
      return;
    }
    void runAction("resolve", "resolve-dispute", { outcome: normalized, reason: reason.trim() });
  };

  const activeReservation = ["reserved", "confirmed"].includes(currentLoad.status);

  return (
    <article className="rounded-2xl border border-line bg-white p-4 transition hover:-translate-y-0.5 hover:shadow-soft">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <div className="flex items-center gap-2 text-xs text-muted"><Package size={14} />{currentLoad.cargo}</div>
          <h3 className="mt-2 font-display text-lg font-bold">
            {currentLoad.origin} <span className="text-sky-500">→</span> {currentLoad.destination}
          </h3>
        </div>
        <StatusBadge status={currentLoad.status} />
      </div>
      <div className="mt-4 grid grid-cols-2 gap-3 text-sm">
        <div className="flex items-center gap-2 text-muted"><Weight size={15} />{Number(currentLoad.weight_tonnes).toLocaleString()} tonnes</div>
        <div className="flex items-center gap-2 text-muted"><MapPin size={15} />{dateFormat.format(new Date(currentLoad.pickup_date))} EAT</div>
      </div>
      <div className="mt-4 flex items-end justify-between border-t border-dashed border-line pt-3">
        <div>
          <p className="text-[11px] text-muted">Offered price</p>
          <p className="font-display text-lg font-extrabold">
            {Number(currentLoad.price).toLocaleString()} <span className="text-xs font-semibold text-muted">{currentLoad.currency}</span>
          </p>
        </div>
        <span className="text-[11px] text-muted">
          ID {currentLoad.id.slice(0, 8)} <ArrowUpRight className="inline" size={12} />
        </span>
      </div>
      {error && <p role="alert" className="mt-3 rounded-lg bg-red-50 p-2 text-xs text-red-700">{error}</p>}
      {notice && <p role="status" className="mt-3 rounded-lg bg-emerald-50 p-2 text-xs text-emerald-800">{notice}</p>}

      {canDispatch && currentLoad.status === "reserved" && (
        <button type="button" onClick={confirmReservation} disabled={Boolean(busy)} className="button-primary mt-4 w-full justify-center disabled:opacity-60">
          {busy === "confirm" ? "Confirming…" : "Confirm reservation"}
        </button>
      )}
      {canDispatch && activeReservation && (
        <div className="mt-2 grid grid-cols-2 gap-2">
          {currentLoad.status === "confirmed" ? (
            <button type="button" onClick={markNoShow} disabled={Boolean(busy)} className="button-secondary justify-center disabled:opacity-60">
              {busy === "no-show" ? "Saving…" : "Mark no-show"}
            </button>
          ) : <span />}
          <button type="button" onClick={openDispute} disabled={Boolean(busy)} className="button-secondary justify-center disabled:opacity-60">
            {busy === "dispute" ? "Saving…" : "Open dispute"}
          </button>
        </div>
      )}
      {canDispatch && currentLoad.status === "confirmed" && (
        <div className="mt-2 grid grid-cols-2 gap-2">
          <button type="button" onClick={complete} disabled={Boolean(busy)} className="button-primary justify-center disabled:opacity-60">
            {busy === "complete" ? "Completing…" : "Mark completed"}
          </button>
          <button type="button" onClick={cancelListing} disabled={Boolean(busy)} className="button-secondary justify-center disabled:opacity-60">
            {busy === "cancel" ? "Cancelling…" : "Cancel"}
          </button>
        </div>
      )}
      {canDispatch && currentLoad.status === "reserved" && (
        <button type="button" onClick={cancelListing} disabled={Boolean(busy)} className="button-secondary mt-2 w-full justify-center disabled:opacity-60">
          {busy === "cancel" ? "Cancelling…" : "Cancel load"}
        </button>
      )}
      {canDispatch && currentLoad.status === "open" && (
        <button type="button" onClick={cancelListing} disabled={Boolean(busy)} className="button-secondary mt-4 w-full justify-center disabled:opacity-60">
          {busy === "cancel" ? "Cancelling…" : "Cancel load"}
        </button>
      )}
      {canDispatch && ["completed", "no_show", "cancelled"].includes(currentLoad.status) && (
        <button type="button" onClick={openDispute} disabled={Boolean(busy)} className="button-secondary mt-4 w-full justify-center disabled:opacity-60">
          {busy === "dispute" ? "Opening…" : "Open dispute"}
        </button>
      )}
      {canDispatch && currentLoad.status === "disputed" && (
        <button type="button" onClick={resolveDispute} disabled={Boolean(busy)} className="button-primary mt-4 w-full justify-center disabled:opacity-60">
          {busy === "resolve" ? "Resolving…" : "Resolve dispute"}
        </button>
      )}
    </article>
  );
}
