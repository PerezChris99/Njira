import { useEffect, useState } from "react";
import api from "../services/api";

const PAGE_SIZE = 20;

export function useCalls() {
  const [calls, setCalls] = useState([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const refresh = async () => {
    setLoading(true);
    try {
      const { data } = await api.get("/api/calls", {
        params: { limit: PAGE_SIZE, offset: (page - 1) * PAGE_SIZE },
      });
      setCalls(data.items || []);
      setTotal(data.total || 0);
      setError("");
    } catch {
      setError("Could not load call activity.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => { refresh(); }, [page]);
  const pageCount = Math.max(1, Math.ceil(total / PAGE_SIZE));
  return { calls, total, page, setPage, pageCount, pageSize: PAGE_SIZE, loading, error, refresh };
}
