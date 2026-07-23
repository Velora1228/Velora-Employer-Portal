"use client";

/* ============================================================================
   AuthProvider — the session boundary for a portal. It owns the in-memory
   access token and the current user identity, and it is the ONLY place that
   talks to the /auth endpoints. Everything downstream reads `useAuth()`. It is
   portal-agnostic (the admin portal is the first consumer; the employer portal
   is next in S1.3) — nothing here is admin-specific.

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
  useState,
} from "react";
import {
  apiFetch,
  registerAuthHandlers,
  setAccessToken,
} from "../api/client";
import type {
  SessionUser,
  AuthStatus,
  LoginOutcome,
  LoginResponse,
  MeResponseRaw,
  TokenResponse,
} from "./types";

interface AuthCtx {
  status: AuthStatus;
  user: SessionUser | null;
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

function mapMe(raw: MeResponseRaw): SessionUser {
  return {
    id: raw.id,
    email: raw.email,
    role: raw.role,
    companyId: raw.company_id,
    isSuperAdmin: raw.is_super_admin,
    mfaEnabled: raw.mfa_enabled,
    permissions: raw.permissions,
    employeeId: raw.employee_id ?? null,
    employeeExternalId: raw.employee_external_id ?? null,
  };
}

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [status, setStatus] = useState<AuthStatus>("loading");
  const [user, setUser] = useState<SessionUser | null>(null);

  const loadMe = useCallback(async () => {
    const raw = await apiFetch<MeResponseRaw>("/auth/me");
    const mapped = mapMe(raw);
    setUser(mapped);
    setStatus("authenticated");
    return mapped;
  }, []);

  const clearSession = useCallback(() => {
    setAccessToken(null);
    setUser(null);
    setStatus("anonymous");
  }, []);

  /** Exchange the refresh cookie for a fresh access token. Returns the new
   *  token (also applied to the client) or null if the session is gone. */
  const refresh = useCallback(async (): Promise<string | null> => {
    try {
      const t = await apiFetch<TokenResponse>("/auth/refresh", {
        method: "POST",
        anonymous: true,
      });
      setAccessToken(t.access_token);
      return t.access_token;
    } catch {
      return null;
    }
  }, []);

  // Register refresh + unauthorized handlers with the client (in an effect, not
  // during render). Stable callbacks → registers once.
  useEffect(() => {
    registerAuthHandlers({ refresh, onUnauthorized: clearSession });
  }, [refresh, clearSession]);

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
        setAccessToken(res.access_token);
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
    [loadMe],
  );

  const verifyMfa = useCallback(
    async (mfaToken: string, code: string) => {
      const t = await apiFetch<TokenResponse>("/auth/mfa/verify", {
        method: "POST",
        anonymous: true,
        body: { mfa_token: mfaToken, code },
      });
      setAccessToken(t.access_token);
      await loadMe();
    },
    [loadMe],
  );

  const completeForcedReset = useCallback(
    async (resetToken: string, newPassword: string) => {
      const t = await apiFetch<TokenResponse>("/auth/password/forced-reset", {
        method: "POST",
        anonymous: true,
        body: { reset_token: resetToken, new_password: newPassword },
      });
      setAccessToken(t.access_token);
      await loadMe();
    },
    [loadMe],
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
