"use client";

/* ============================================================================
   The RBAC boundary for the entire /admin tree. It gates on the backend's own
   authority — `me.is_super_admin` from GET /auth/me — never on anything the
   client could forge. Three states:
     · loading      → a neutral splash while the session resolves
     · anonymous    → redirect to /admin/login
     · authenticated but NOT super-admin → an explicit "no access" wall
                       (a valid Velora user in the wrong place; not a redirect
                       loop, and never a silent blank)
   Only a confirmed super-admin renders `children`.
   ========================================================================== */

import { useEffect } from "react";
import { useRouter } from "next/navigation";
import { useAuth } from "../auth/AuthProvider";
import { FullPageMessage, FullPageSpinner } from "./Loading";

export function RequireSuperAdmin({ children }: { children: React.ReactNode }) {
  const { status, user } = useAuth();
  const router = useRouter();

  useEffect(() => {
    if (status === "anonymous") router.replace("/admin/login");
  }, [status, router]);

  if (status === "loading") {
    return <FullPageSpinner label="Verifying your session…" />;
  }

  if (status === "anonymous") {
    return <FullPageSpinner label="Redirecting to sign in…" />;
  }

  if (!user?.isSuperAdmin) {
    return (
      <FullPageMessage
        title="Admin access only"
        body="Your account is signed in, but the Velora admin console is restricted to platform administrators. If you manage a company, use the employer portal instead."
      />
    );
  }

  return <>{children}</>;
}
