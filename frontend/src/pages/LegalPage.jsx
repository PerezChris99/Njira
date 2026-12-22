import { Link } from "react-router-dom";
import Footer from "../components/Footer";

export default function LegalPage({ title, updated, children }) {
  return (
    <div className="min-h-screen bg-paper">
      <header className="border-b border-line bg-white"><div className="mx-auto flex max-w-4xl items-center justify-between px-5 py-4"><Link to="/" className="font-display text-xl font-extrabold">Njira</Link><Link to="/login" className="text-sm font-semibold text-sky-700">Operator login</Link></div></header>
      <main className="mx-auto max-w-4xl px-5 py-12">
        <p className="text-xs font-bold uppercase tracking-wider text-sky-700">Njira service information</p>
        <h1 className="font-display mt-2 text-3xl font-extrabold sm:text-4xl">{title}</h1>
        <p className="mt-2 text-xs text-muted">Last updated: {updated}</p>
        <article className="surface legal-copy mt-8 space-y-5 p-6 sm:p-10">{children}</article>
        <p className="mt-6 text-xs leading-5 text-muted">These draft notices must be completed with the operating entity's legal identity and reviewed before public launch.</p>
      </main>
      <Footer />
    </div>
  );
}
