import { create } from "zustand";
import api from "../services/api";

const readToken = () => {
  try { return sessionStorage.getItem("njira_access_token") || ""; }
  catch { return ""; }
};

export const useAuthStore = create((set, get) => ({
  token: readToken(),
  operator: null,
  loading: false,
  initialized: false,
  error: "",

  login: async (email, password) => {
    set({ loading: true, error: "" });
    try {
      const { data } = await api.post("/api/auth/token", { email, password });
      sessionStorage.setItem("njira_access_token", data.access_token);
      set({
        token: data.access_token,
        operator: {
          email: data.email,
          full_name: data.full_name,
          role: data.role,
        },
        loading: false,
        initialized: true,
        error: "",
      });
      return true;
    } catch {
      set({ loading: false, error: "The email or password was not accepted." });
      return false;
    }
  },

  hydrate: async () => {
    const token = get().token;
    if (!token) {
      set({ initialized: true, operator: null });
      return null;
    }
    try {
      const { data } = await api.get("/api/auth/me");
      set({ operator: data, initialized: true });
      return data;
    } catch {
      set({ token: "", operator: null, initialized: true });
      try { sessionStorage.removeItem("njira_access_token"); } catch { /* storage may be disabled */ }
      return null;
    }
  },

  logout: () => {
    try { sessionStorage.removeItem("njira_access_token"); } catch { /* storage may be disabled */ }
    set({ token: "", operator: null, error: "", initialized: true });
  },
}));
