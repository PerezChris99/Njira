import { useRef, useState } from "react";
import { ArrowLeft, PackagePlus } from "lucide-react";
import { Link, useNavigate } from "react-router-dom";
import api from "../services/api";

const originCurrency = {
  kampala:"UGX", gulu:"UGX", mbale:"UGX", mbarara:"UGX", jinja:"UGX", lira:"UGX",
  "fort portal":"UGX", arua:"UGX", mukono:"UGX", masaka:"UGX", entebbe:"UGX",
  mombasa:"KES", nairobi:"KES", eldoret:"KES", kisumu:"KES", nakuru:"KES",
  thika:"KES", malaba:"KES", busia:"KES", kigali:"RWF", kigoma:"TZS", "dar es salaam":"TZS",
};
const eatDate = () => new Date(Date.now() + 3 * 60 * 60 * 1000).toISOString().slice(0, 10);
const initial = { origin:"", destination:"", cargo:"", weight_tonnes:"", pickup_date:"",
  pickup_time:"08:00", price:"", currency:"UGX", shipper_phone:"", shipper_name:"",
  notes:"", shipper_sms_consent:false };

const IDEMPOTENCY_STORAGE_KEY = "njira_load_post_idempotency_key";

function createIdempotencyKey() {
  const key = crypto.randomUUID();
  try { sessionStorage.setItem(IDEMPOTENCY_STORAGE_KEY, key); } catch { /* storage may be disabled */ }
  return key;
}

function getInitialIdempotencyKey() {
  try {
    const existing = sessionStorage.getItem(IDEMPOTENCY_STORAGE_KEY);
    if (existing) return existing;
  } catch { /* storage may be disabled */ }
  return createIdempotencyKey();
}

export default function PostLoadPage() {
  const [form, setForm] = useState(initial);
  const idempotencyKey = useRef(null);
  if (idempotencyKey.current === null) {
    idempotencyKey.current = getInitialIdempotencyKey();
  }
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const navigate = useNavigate();

  const update = (event) => {
    const { name, value, type, checked } = event.target;
    idempotencyKey.current = createIdempotencyKey();
    setForm((current) => ({
      ...current,
      [name]:type === "checkbox" ? checked : value,
      ...(name === "origin" && originCurrency[value.trim().toLowerCase()]
        ? { currency:originCurrency[value.trim().toLowerCase()] } : {}),
    }));
  };

  const submit = async (event) => {
    event.preventDefault();
    setBusy(true); setError("");
    try {
      const pickup = new Date(`${form.pickup_date}T${form.pickup_time}:00+03:00`);
      if (Number.isNaN(pickup.getTime()) || pickup.getTime() <= Date.now()) {
        throw new Error("Choose a future pickup date and time in East Africa Time.");
      }
      if (!form.shipper_sms_consent) throw new Error("Shipper SMS consent is required.");
      await api.post("/api/loads", {
        origin:form.origin.trim(), destination:form.destination.trim(), cargo:form.cargo.trim(),
        weight_tonnes:Number(form.weight_tonnes), pickup_date:pickup.toISOString(),
        price:Number(form.price), currency:form.currency, shipper_phone:form.shipper_phone.trim(),
        shipper_name:form.shipper_name.trim() || null, notes:form.notes.trim() || null,
        shipper_sms_consent:form.shipper_sms_consent,
      }, { headers: { "Idempotency-Key": idempotencyKey.current } });
      try { sessionStorage.removeItem(IDEMPOTENCY_STORAGE_KEY); } catch { /* storage may be disabled */ }
      navigate("/loads", { replace:true });
    } catch (err) {
      setError(err.response?.data?.detail || err.message || "The load could not be saved.");
    } finally { setBusy(false); }
  };

  return (
    <div className="mx-auto max-w-3xl space-y-6">
      <Link to="/loads" className="inline-flex items-center gap-2 text-sm font-semibold text-muted hover:text-ink"><ArrowLeft size={15} /> Back to load board</Link>
      <div><p className="text-xs font-bold uppercase tracking-wider text-sky-700">Marketplace supply</p><h1 className="font-display mt-1 text-3xl font-extrabold">Post a load</h1><p className="mt-2 text-sm text-muted">This load becomes searchable by the Njira voice agent after it is saved.</p></div>
      <form onSubmit={submit} className="surface space-y-6 p-5 sm:p-8">
        <div className="grid gap-4 sm:grid-cols-2">
          <div><label className="label" htmlFor="origin">Pickup town (supported corridors)</label><input className="field" id="origin" name="origin" required minLength="2" maxLength="120" list="towns" value={form.origin} onChange={update} placeholder="Gulu" /><TownList /></div>
          <div><label className="label" htmlFor="destination">Destination town (supported corridors)</label><input className="field" id="destination" name="destination" required minLength="2" maxLength="120" list="towns" value={form.destination} onChange={update} placeholder="Kampala" /></div>
          <div><label className="label" htmlFor="cargo">Cargo</label><input className="field" id="cargo" name="cargo" required maxLength="160" value={form.cargo} onChange={update} placeholder="Maize" /></div>
          <div><label className="label" htmlFor="weight_tonnes">Weight (tonnes)</label><input className="field" id="weight_tonnes" name="weight_tonnes" type="number" min="0.01" max="100" step="0.01" required value={form.weight_tonnes} onChange={update} placeholder="12" /></div>
          <div><label className="label" htmlFor="pickup_date">Pickup date</label><input className="field" id="pickup_date" name="pickup_date" type="date" required min={eatDate()} value={form.pickup_date} onChange={update} /></div>
          <div><label className="label" htmlFor="pickup_time">Pickup time (East Africa Time, UTC+3)</label><input className="field" id="pickup_time" name="pickup_time" type="time" required value={form.pickup_time} onChange={update} /></div>
          <div><label className="label" htmlFor="price">Offered price</label><input className="field" id="price" name="price" type="number" min="1" step="0.01" required value={form.price} onChange={update} placeholder="45000" /></div>
          <div><label className="label" htmlFor="currency">Price currency (determined by origin)</label><select className="field" id="currency" name="currency" value={form.currency} onChange={update}><option value="UGX">UGX — Uganda shilling</option><option value="KES">KES — Kenya shilling</option><option value="RWF">RWF — Rwanda franc</option><option value="TZS">TZS — Tanzania shilling</option></select></div>
          <div><label className="label" htmlFor="shipper_name">Shipper name</label><input className="field" id="shipper_name" name="shipper_name" maxLength="160" value={form.shipper_name} onChange={update} placeholder="Company or contact" /></div>
          <div><label className="label" htmlFor="shipper_phone">Shipper phone (E.164 format)</label><input className="field" id="shipper_phone" name="shipper_phone" type="tel" required pattern="\+[1-9][0-9]{7,14}" maxLength="20" value={form.shipper_phone} onChange={update} placeholder="+256…" /></div>
        </div>
        <div><label className="label" htmlFor="notes">Pickup instructions (optional)</label><textarea className="field min-h-24" id="notes" name="notes" maxLength="2000" value={form.notes} onChange={update} placeholder="Depot, gate, loading notes…" /></div>
        <label className="flex items-start gap-3 rounded-xl border border-line bg-gray-50 p-4 text-sm leading-6 text-muted">
          <input type="checkbox" name="shipper_sms_consent" checked={form.shipper_sms_consent} onChange={update} className="mt-1 h-4 w-4 accent-yellow-400" required />
          <span>I am authorized to publish this load and to receive operational SMS notifications at the listed shipper number if a driver reserves it.</span>
        </label>
        {error && <p role="alert" className="rounded-xl bg-red-50 p-3 text-sm text-red-700">{error}</p>}
        <div className="flex flex-wrap items-center justify-between gap-3 border-t border-line pt-5"><p className="text-xs leading-5 text-muted">Only post cargo and contacts you are authorized to publish.</p><button disabled={busy} className="button-primary disabled:opacity-60"><PackagePlus size={16} />{busy ? "Saving…" : "Publish load"}</button></div>
      </form>
    </div>
  );
}

function TownList() {
  const towns = ["Gulu","Kampala","Mbale","Mbarara","Jinja","Lira","Fort Portal","Arua","Mukono","Masaka","Entebbe","Mombasa","Nairobi","Eldoret","Kisumu","Nakuru","Thika","Malaba","Busia","Kigali","Kigoma","Dar es Salaam"];
  return <datalist id="towns">{towns.map((town) => <option key={town} value={town} />)}</datalist>;
}
