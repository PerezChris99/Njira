import { useEffect, useState } from "react";
import api from "../services/api";

export function useCalls() {
  const [calls, setCalls] = useState([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const refresh = async () => {
    setLoading(true);
    try {
      const { data } = await api.get("/api/calls", { params: { limit: 30, offset: 0 } });
      setCalls(data.items || []);
      setTotal(data.total || 0);
      setError("");
    } catch {
      setError("Could not load call activity.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => { refresh(); }, []);
  return { calls, total, loading, error, refresh };
}
