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
  mfaRequired: false,
  error: "",

  login: async (email, password, mfaCode = "") => {
    set({ loading: true, error: "" });
    try {
      const payload = { email, password };
      if (mfaCode) payload.mfa_code = mfaCode;
      const { data } = await api.post("/api/auth/token", payload);

      if (data.mfa_required) {
        set({ loading: false, mfaRequired: true, error: "" });
        return { mfaRequired: true };
      }

      sessionStorage.setItem("njira_access_token", data.access_token);
      set({
        token: data.access_token,
        operator: {
          email: data.email,
          full_name: data.full_name,
          role: data.role,
          mfa_enabled: data.mfa_enabled,
          mfa_setup_only: data.mfa_setup_only || false,
        },
        loading: false,
        initialized: true,
        mfaRequired: false,
        error: "",
      });
      return {
        success: true,
        mfaEnrollmentRequired: data.mfa_enrollment_required || false,
      };
    } catch (err) {
      set({
        loading: false,
        error: err.response?.data?.detail || "The email, password or MFA code was not accepted.",
      });
      return { success: false };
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
      set({ operator: data, initialized: true, mfaRequired: false });
      return data;
    } catch {
      set({ token: "", operator: null, initialized: true });
      try { sessionStorage.removeItem("njira_access_token"); } catch { /* storage may be disabled */ }
      return null;
    }
  },

  logout: () => {
    try { sessionStorage.removeItem("njira_access_token"); } catch { /* storage may be disabled */ }
    set({ token: "", operator: null, error: "", initialized: true, mfaRequired: false });
  },
}));
