import { useEffect, useState } from "react";
import api from "../services/api";

export function useLoads(status = "") {
  const [loads, setLoads] = useState([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const refresh = async () => {
    setLoading(true);
    try {
      const params = { limit: 50, offset: 0 };
      if (status) params.status = status;
      const { data } = await api.get("/api/loads", { params });
      setLoads(data.items || []);
      setTotal(data.total || 0);
      setError("");
    } catch {
      setError("Could not load marketplace data. Check the API connection.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => { refresh(); }, [status]);
  return { loads, total, loading, error, refresh };
}
