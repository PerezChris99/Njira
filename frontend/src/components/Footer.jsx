import { Link } from "react-router-dom";

export default function Footer() {
  return (
    <footer className="border-t border-line bg-white">
      <div className="mx-auto flex max-w-[1440px] flex-col gap-3 px-5 py-5 text-xs text-muted sm:flex-row sm:items-center sm:justify-between sm:px-8">
        <p>© {new Date().getFullYear()} Njira. Built for the road ahead.</p>
        <nav aria-label="Legal" className="flex flex-wrap gap-4">
          <Link className="hover:text-ink" to="/privacy">Privacy</Link>
          <Link className="hover:text-ink" to="/terms">Terms</Link>
          <Link className="hover:text-ink" to="/cookies">Cookies</Link>
          <Link className="hover:text-ink" to="/contact">Contact</Link>
        </nav>
      </div>
    </footer>
  );
}
