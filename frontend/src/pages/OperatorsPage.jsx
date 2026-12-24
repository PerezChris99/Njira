import { useCallback, useEffect, useState } from "react";
import { KeyRound, RefreshCw, ShieldCheck, UserPlus, Users } from "lucide-react";
import api from "../services/api";

const emptyForm = { email: "", full_name: "", password: "", role: "dispatcher" };

export default function OperatorsPage() {
  const [operators, setOperators] = useState([]);
  const [form, setForm] = useState(emptyForm);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  const refresh = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const { data } = await api.get("/api/operators");
      setOperators(data);
    } catch (err) {
      setError(err.response?.data?.detail || "Could not load operator accounts.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => { void refresh(); }, [refresh]);

  const submit = async (event) => {
    event.preventDefault();
    setSaving(true);
    setError("");
    setNotice("");
    try {
      await api.post("/api/operators", form);
      setForm(emptyForm);
      setNotice("Operator account created.");
      await refresh();
    } catch (err) {
      setError(err.response?.data?.detail || "Could not create operator account.");
    } finally {
      setSaving(false);
    }
  };

  const updateOperator = async (operator, patch) => {
    setError("");
    setNotice("");
    try {
      await api.patch(`/api/operators/${operator.id}`, patch);
      setNotice(`Updated ${operator.email}.`);
      await refresh();
    } catch (err) {
      setError(err.response?.data?.detail || "Could not update operator account.");
    }
  };

  const resetPassword = async (operator) => {
    const password = window.prompt("Enter a new password (at least 12 characters):");
    if (password === null) return;
    if (password.length < 12) {
      setError("Passwords must contain at least 12 characters.");
      return;
    }
    await updateOperator(operator, { password });
  };

  return (
    <div className="space-y-6">
      <header className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <p className="text-xs font-bold uppercase tracking-wider text-sky-700">Access control</p>
          <h1 className="font-display mt-1 text-3xl font-extrabold">Operator accounts</h1>
          <p className="mt-2 text-sm text-muted">Create staff accounts and assign the minimum required role.</p>
        </div>
        <button type="button" onClick={refresh} className="button-secondary"><RefreshCw size={15} /> Refresh</button>
      </header>

      <section className="surface p-5 sm:p-6">
        <div className="mb-4 flex items-center gap-3">
          <span className="grid h-10 w-10 place-items-center rounded-xl bg-sky-50 text-sky-700"><UserPlus size={18}/></span>
          <div><h2 className="font-display text-lg font-extrabold">Create an operator</h2><p className="text-xs text-muted">Passwords are stored as bcrypt hashes.</p></div>
        </div>
        <form onSubmit={submit} className="grid gap-4 sm:grid-cols-2">
          <label className="text-sm font-semibold">Full name
            <input className="field mt-1" required minLength={2} maxLength={160} value={form.full_name} onChange={e=>setForm({...form,full_name:e.target.value})}/>
          </label>
          <label className="text-sm font-semibold">Email
            <input className="field mt-1" type="email" required maxLength={254} value={form.email} onChange={e=>setForm({...form,email:e.target.value})}/>
          </label>
          <label className="text-sm font-semibold">Temporary password
            <input className="field mt-1" type="password" required minLength={12} maxLength={200} autoComplete="new-password" value={form.password} onChange={e=>setForm({...form,password:e.target.value})}/>
          </label>
          <label className="text-sm font-semibold">Role
            <select className="field mt-1" value={form.role} onChange={e=>setForm({...form,role:e.target.value})}>
              <option value="dispatcher">Dispatcher</option>
              <option value="viewer">Viewer</option>
              <option value="auditor">Auditor</option>
              <option value="owner">Owner</option>
            </select>
          </label>
          <div className="sm:col-span-2"><button disabled={saving} className="button-primary disabled:opacity-60"><UserPlus size={15}/>{saving ? "Creating…" : "Create account"}</button></div>
        </form>
      </section>

      {error && <p role="alert" className="rounded-xl bg-red-50 p-3 text-sm text-red-700">{error}</p>}
      {notice && <p role="status" className="rounded-xl bg-emerald-50 p-3 text-sm text-emerald-800">{notice}</p>}

      <section className="surface overflow-hidden">
        <div className="flex items-center justify-between border-b border-line p-5"><div className="flex items-center gap-3"><Users className="text-sky-700"/><h2 className="font-display text-lg font-extrabold">Accounts</h2></div><span className="text-xs text-muted">{operators.length} total</span></div>
        {loading ? <p className="p-6 text-sm text-muted">Loading operator accounts…</p> : operators.length === 0 ? <p className="p-6 text-sm text-muted">No operator accounts have been created.</p> : (
          <div className="divide-y divide-line">
            {operators.map(operator => (
              <article key={operator.id} className="flex flex-wrap items-center justify-between gap-4 p-4 sm:px-5">
                <div className="min-w-0">
                  <p className="font-semibold">{operator.full_name}</p>
                  <p className="break-all text-xs text-muted">{operator.email}</p>
                  <p className="mt-1 text-[11px] text-muted">Last login: {operator.last_login_at ? new Date(operator.last_login_at).toLocaleString() : "Never"}</p>
                </div>
                <div className="flex flex-wrap items-center gap-2">
                  <select aria-label={`Role for ${operator.email}`} className="field !w-auto !py-2 text-xs" value={operator.role} onChange={e=>updateOperator(operator,{role:e.target.value})}>
                    <option value="owner">Owner</option><option value="dispatcher">Dispatcher</option><option value="viewer">Viewer</option><option value="auditor">Auditor</option>
                  </select>
                  <span className={`rounded-full px-2.5 py-1 text-xs font-semibold ${operator.is_active ? "bg-emerald-50 text-emerald-800" : "bg-gray-100 text-gray-600"}`}>{operator.is_active ? "Active" : "Disabled"}</span>
                  <button type="button" onClick={()=>resetPassword(operator)} className="button-secondary !px-2.5 !py-2" aria-label={`Reset password for ${operator.email}`}><KeyRound size={14}/></button>
                  <button type="button" onClick={()=>updateOperator(operator,{is_active:!operator.is_active})} className="button-secondary !px-2.5 !py-2 text-xs">{operator.is_active ? "Disable" : "Enable"}</button>
                </div>
              </article>
            ))}
          </div>
        )}
      </section>
      <p className="flex items-start gap-2 text-xs leading-5 text-muted"><ShieldCheck size={15} className="mt-0.5 shrink-0"/>Owner permissions are required for this page. At least one active owner must remain; you cannot demote or disable your own owner account.</p>
    </div>
  );
}
