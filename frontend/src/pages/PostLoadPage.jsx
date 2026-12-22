import { useState } from "react";
import { ArrowLeft, CheckCircle2, PackagePlus } from "lucide-react";
import { Link, useNavigate } from "react-router-dom";
import api from "../services/api";

const initial = { origin: "", destination: "", cargo: "", weight_tonnes: "", pickup_date: "", pickup_time: "08:00", price: "", currency: "UGX", shipper_phone: "", shipper_name: "", notes: "" };

export default function PostLoadPage() {
  const [form, setForm] = useState(initial);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const navigate = useNavigate();
  const update = (event) => setForm((current) => ({ ...current, [event.target.name]: event.target.value }));
  const submit = async (event) => {
    event.preventDefault();
    setBusy(true); setError("");
    try {
      const pickup = new Date(`${form.pickup_date}T${form.pickup_time}:00`);
      if (Number.isNaN(pickup.getTime()) || pickup.getTime() < Date.now()) throw new Error("Choose a future pickup date and time.");
      await api.post("/api/loads", {
        origin: form.origin.trim(), destination: form.destination.trim(), cargo: form.cargo.trim(),
        weight_tonnes: Number(form.weight_tonnes), pickup_date: pickup.toISOString(),
        price: Number(form.price), currency: form.currency, shipper_phone: form.shipper_phone.trim(),
        shipper_name: form.shipper_name.trim() || null, notes: form.notes.trim() || null,
      });
      navigate("/loads", { replace: true });
    } catch (err) {
      setError(err.response?.data?.detail || err.message || "The load could not be saved.");
    } finally { setBusy(false); }
  };

  return (
    <div className="mx-auto max-w-3xl space-y-6">
      <Link to="/loads" className="inline-flex items-center gap-2 text-sm font-semibold text-muted hover:text-ink"><ArrowLeft size={15} /> Back to load board</Link>
      <div><p className="text-xs font-bold uppercase tracking-wider text-sky-700">Marketplace supply</p><h1 className="font-display mt-1 text-3xl font-extrabold">Post a load</h1><p className="mt-2 text-sm text-muted">This load will become searchable by the Njira voice agent after it is saved.</p></div>
      <form onSubmit={submit} className="surface space-y-6 p-5 sm:p-8">
        <div className="grid gap-4 sm:grid-cols-2">
          <div><label className="label" htmlFor="origin">Pickup town</label><input className="field" id="origin" name="origin" required minLength="2" maxLength="120" value={form.origin} onChange={update} placeholder="Gulu" /></div>
          <div><label className="label" htmlFor="destination">Destination town</label><input className="field" id="destination" name="destination" required minLength="2" maxLength="120" value={form.destination} onChange={update} placeholder="Kampala" /></div>
          <div><label className="label" htmlFor="cargo">Cargo</label><input className="field" id="cargo" name="cargo" required maxLength="160" value={form.cargo} onChange={update} placeholder="Maize" /></div>
          <div><label className="label" htmlFor="weight_tonnes">Weight (tonnes)</label><input className="field" id="weight_tonnes" name="weight_tonnes" type="number" min="0.01" max="100" step="0.01" required value={form.weight_tonnes} onChange={update} placeholder="12" /></div>
          <div><label className="label" htmlFor="pickup_date">Pickup date</label><input className="field" id="pickup_date" name="pickup_date" type="date" required min={new Date().toISOString().slice(0, 10)} value={form.pickup_date} onChange={update} /></div>
          <div><label className="label" htmlFor="pickup_time">Pickup time</label><input className="field" id="pickup_time" name="pickup_time" type="time" required value={form.pickup_time} onChange={update} /></div>
          <div><label className="label" htmlFor="price">Offered price</label><input className="field" id="price" name="price" type="number" min="1" step="0.01" required value={form.price} onChange={update} placeholder="45000" /></div>
          <div><label className="label" htmlFor="currency">Currency</label><select className="field" id="currency" name="currency" value={form.currency} onChange={update}><option value="UGX">UGX — Uganda shilling</option><option value="KES">KES — Kenya shilling</option></select></div>
          <div><label className="label" htmlFor="shipper_name">Shipper name</label><input className="field" id="shipper_name" name="shipper_name" maxLength="160" value={form.shipper_name} onChange={update} placeholder="Company or contact" /></div>
          <div><label className="label" htmlFor="shipper_phone">Shipper phone (international)</label><input className="field" id="shipper_phone" name="shipper_phone" type="tel" required maxLength="20" value={form.shipper_phone} onChange={update} placeholder="+256…" /></div>
        </div>
        <div><label className="label" htmlFor="notes">Pickup instructions (optional)</label><textarea className="field min-h-24" id="notes" name="notes" maxLength="2000" value={form.notes} onChange={update} placeholder="Depot, gate, loading notes…" /></div>
        {error && <p role="alert" className="rounded-xl bg-red-50 p-3 text-sm text-red-700">{error}</p>}
        <div className="flex flex-wrap items-center justify-between gap-3 border-t border-line pt-5"><p className="text-xs leading-5 text-muted">Only post cargo and contacts you are authorized to publish.</p><button disabled={busy} className="button-primary disabled:opacity-60"><PackagePlus size={16} />{busy ? "Saving…" : "Publish load"}</button></div>
      </form>
    </div>
  );
}
