"use client";

/* ============================================================================
   RBAC boundary for the employer portal. It gates on the backend's authority
   (the session resolved from /auth/me), never on client-forgeable state:
     · loading      → a neutral splash while the session resolves
     · anonymous    → redirect to /login
     · super_admin  → redirect to /admin (their console is the admin portal, not
                      the employer app; not a redirect loop, never a blank)
   Any authenticated tenant user (company_admin, hr_manager, finance_officer,
   compliance_officer) renders `children`. Mirrors the admin RequireSuperAdmin.
   ========================================================================== */

import { useEffect } from "react";
import { useRouter } from "next/navigation";
import { useAuth } from "@/shared";

const splash: React.CSSProperties = {
  minHeight: "100dvh",
  display: "grid",
  placeItems: "center",
  color: "var(--muted)",
  fontSize: "0.92rem",
};

export function RequireEmployer({ children }: { children: React.ReactNode }) {
  const { status, user } = useAuth();
  const router = useRouter();

  useEffect(() => {
    if (status === "anonymous") {
      router.replace("/login");
    } else if (status === "authenticated" && user?.isSuperAdmin) {
      router.replace("/admin");
    }
  }, [status, user, router]);

  if (status === "loading") {
    return <div style={splash}>Loading your workspace…</div>;
  }
  if (status === "anonymous") {
    return <div style={splash}>Redirecting to sign in…</div>;
  }
  if (user?.isSuperAdmin) {
    return <div style={splash}>Redirecting to the admin console…</div>;
  }

  return <>{children}</>;
}
