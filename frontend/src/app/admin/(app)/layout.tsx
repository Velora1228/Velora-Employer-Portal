"use client";

/* The guarded console. Everything under (app) is wrapped by RequireSuperAdmin
   (the RBAC boundary → only a confirmed super-admin renders) and the AppShell
   (sidebar + topbar + error boundary). Feature routes render page content into
   here; they never own chrome or re-check auth. */

import { AppShell, RequireSuperAdmin } from "@/admin/shared";

export default function AdminAppLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <RequireSuperAdmin>
      <AppShell>{children}</AppShell>
    </RequireSuperAdmin>
  );
}
