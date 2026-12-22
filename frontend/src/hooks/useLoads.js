import { useEffect, useState } from "react";
import api from "../services/api";

const PAGE_SIZE = 18;

export function useLoads(status = "") {
  const [loads, setLoads] = useState([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const refresh = async () => {
    setLoading(true);
    try {
      const params = { limit: PAGE_SIZE, offset: (page - 1) * PAGE_SIZE };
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

  useEffect(() => { refresh(); }, [status, page]);
  const pageCount = Math.max(1, Math.ceil(total / PAGE_SIZE));
  return { loads, total, page, setPage, pageCount, loading, error, refresh, pageSize: PAGE_SIZE };
}
