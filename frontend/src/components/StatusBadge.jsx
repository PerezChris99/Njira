export default function StatusBadge({ status = "open" }) {
  const normalized = String(status).toLowerCase();
  const safe = ["open", "reserved", "confirmed", "cancelled", "error"].includes(normalized) ? normalized : "error";
  return <span className={`status status-${safe}`}>{safe.replaceAll("_", " ")}</span>;
}
