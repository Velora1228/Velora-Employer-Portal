"use client";

/* ============================================================================
   AuthProvider — the admin portal's session boundary. It owns the in-memory
   access token and the current super-admin identity, and it is the ONLY place
   that talks to the /auth endpoints. Everything downstream reads `useAuth()`.

   Token strategy: the access token lives in memory (module state in client.ts +
   this provider). The refresh token is an httpOnly cookie the backend set at
   login, so a page reload re-establishes the session via POST /auth/refresh —
   no token in localStorage, nothing for XSS to read.

   Login honors all three backend branches: authenticated / mfa_required /
   password_reset_required. The provider exposes the primitives; the login
   screen drives the multi-step UI.
   ========================================================================== */

import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useRef,
  useState,
} from "react";
import {
  apiFetch,
  registerAuthHandlers,
  setAccessToken,
} from "../api/client";
import type {
  AdminUser,
  AuthStatus,
  LoginOutcome,
  LoginResponse,
  MeResponseRaw,
  TokenResponse,
} from "./types";

interface AuthCtx {
  status: AuthStatus;
  user: AdminUser | null;
  login: (email: string, password: string) => Promise<LoginOutcome>;
  verifyMfa: (mfaToken: string, code: string) => Promise<void>;
  completeForcedReset: (resetToken: string, newPassword: string) => Promise<void>;
  logout: () => Promise<void>;
}

const Ctx = createContext<AuthCtx | null>(null);

export function useAuth(): AuthCtx {
  const ctx = useContext(Ctx);
  if (!ctx) throw new Error("useAuth must be used within AuthProvider");
  return ctx;
}

function mapMe(raw: MeResponseRaw): AdminUser {
  return {
    id: raw.id,
    email: raw.email,
    role: raw.role,
    companyId: raw.company_id,
    isSuperAdmin: raw.is_super_admin,
    mfaEnabled: raw.mfa_enabled,
    permissions: raw.permissions,
  };
}

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [status, setStatus] = useState<AuthStatus>("loading");
  const [user, setUser] = useState<AdminUser | null>(null);

  // Kept in a ref so the client's refresh handler always sees the latest value
  // without re-registering on every render.
  const applyToken = useCallback((token: string | null) => {
    setAccessToken(token);
  }, []);

  const loadMe = useCallback(async () => {
    const raw = await apiFetch<MeResponseRaw>("/auth/me");
    const mapped = mapMe(raw);
    setUser(mapped);
    setStatus("authenticated");
    return mapped;
  }, []);

  const clearSession = useCallback(() => {
    applyToken(null);
    setUser(null);
    setStatus("anonymous");
  }, [applyToken]);

  /** Exchange the refresh cookie for a fresh access token. Returns the new
   *  token (also applied to the client) or null if the session is gone. */
  const refresh = useCallback(async (): Promise<string | null> => {
    try {
      const t = await apiFetch<TokenResponse>("/auth/refresh", {
        method: "POST",
        anonymous: true,
      });
      applyToken(t.access_token);
      return t.access_token;
    } catch {
      return null;
    }
  }, [applyToken]);

  // Register refresh + unauthorized handlers with the client exactly once.
  const registered = useRef(false);
  if (!registered.current) {
    registered.current = true;
    registerAuthHandlers({
      refresh,
      onUnauthorized: () => clearSession(),
    });
  }

  // On mount: try to resume a session from the refresh cookie.
  useEffect(() => {
    let cancelled = false;
    (async () => {
      const token = await refresh();
      if (cancelled) return;
      if (!token) {
        setStatus("anonymous");
        return;
      }
      try {
        await loadMe();
      } catch {
        if (!cancelled) clearSession();
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [refresh, loadMe, clearSession]);

  const login = useCallback(
    async (email: string, password: string): Promise<LoginOutcome> => {
      const res = await apiFetch<LoginResponse>("/auth/login", {
        method: "POST",
        anonymous: true,
        body: { email, password },
      });
      if (res.status === "authenticated" && res.access_token) {
        applyToken(res.access_token);
        await loadMe();
        return { kind: "authenticated" };
      }
      if (res.status === "mfa_required" && res.mfa_token) {
        return { kind: "mfa_required", mfaToken: res.mfa_token };
      }
      return {
        kind: "password_reset_required",
        resetToken: res.reset_token ?? "",
      };
    },
    [applyToken, loadMe],
  );

  const verifyMfa = useCallback(
    async (mfaToken: string, code: string) => {
      const t = await apiFetch<TokenResponse>("/auth/mfa/verify", {
        method: "POST",
        anonymous: true,
        body: { mfa_token: mfaToken, code },
      });
      applyToken(t.access_token);
      await loadMe();
    },
    [applyToken, loadMe],
  );

  const completeForcedReset = useCallback(
    async (resetToken: string, newPassword: string) => {
      const t = await apiFetch<TokenResponse>("/auth/password/forced-reset", {
        method: "POST",
        anonymous: true,
        body: { reset_token: resetToken, new_password: newPassword },
      });
      applyToken(t.access_token);
      await loadMe();
    },
    [applyToken, loadMe],
  );

  const logout = useCallback(async () => {
    try {
      await apiFetch("/auth/logout", { method: "POST" });
    } catch {
      // Even if the call fails, drop the local session.
    }
    clearSession();
  }, [clearSession]);

  const value: AuthCtx = {
    status,
    user,
    login,
    verifyMfa,
    completeForcedReset,
    logout,
  };

  return <Ctx.Provider value={value}>{children}</Ctx.Provider>;
}
