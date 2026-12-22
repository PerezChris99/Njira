const variants = new Set([
  "open", "matched", "reserved", "confirmed", "cancelled", "error",
  "in_progress", "no_match", "completed",
]);

export default function StatusBadge({ status = "open" }) {
  const normalized = String(status).toLowerCase();
  const safe = variants.has(normalized) ? normalized : "error";
  return <span className={`status status-${safe}`}>{safe.replaceAll("_", " ")}</span>;
}
