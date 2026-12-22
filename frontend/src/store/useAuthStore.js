import { create } from "zustand";
import api from "../services/api";

export const useAuthStore = create((set) => ({
  token: sessionStorage.getItem("njira_access_token") || "",
  loading: false,
  error: "",
  login: async (email, password) => {
    set({ loading: true, error: "" });
    try {
      const { data } = await api.post("/api/auth/token", { email, password });
      sessionStorage.setItem("njira_access_token", data.access_token);
      set({ token: data.access_token, loading: false, error: "" });
      return true;
    } catch {
      set({ loading: false, error: "The email or password was not accepted." });
      return false;
    }
  },
  logout: () => {
    sessionStorage.removeItem("njira_access_token");
    set({ token: "", error: "" });
  },
}));
