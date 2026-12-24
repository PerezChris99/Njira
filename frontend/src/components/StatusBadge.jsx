const variants = new Set([
  "open","matched","reserved","confirmed","cancelled","expired","completed","no_show","disputed","error","in_progress","no_match","completed",
  "pending","submitting","sending","scheduled","queued","accepted","sent","delivered","read","failed","undelivered","uncertain","canceled",
]);

export default function StatusBadge({status="open"}) {
  const normalized = String(status).toLowerCase();
  const safe = variants.has(normalized) ? normalized : "error";
  return <span className={`status status-${safe}`}>{safe.replaceAll("_"," ")}</span>;
}
