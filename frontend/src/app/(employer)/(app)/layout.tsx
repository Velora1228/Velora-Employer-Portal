import type { Metadata } from "next";
import { QueryProvider } from "@/shared";
import { RequireEmployer } from "@/components/auth/RequireEmployer";
import { PortalProvider } from "@/components/providers/PortalProvider";
import { AppShell } from "@/components/shell/AppShell";

export const metadata: Metadata = {
  title: "Operations · Velora",
  description:
    "Employer operations hub for the Velora salary-advance program — portfolio health, approvals, and workforce activity.",
};

/* The authenticated employer surface: RBAC guard → server-state cache → portal
   context → chrome. PortalProvider derives identity from the live session, so it
   must sit BELOW RequireEmployer — which blocks until an authenticated
   (non-super) user exists, guaranteeing a session for the provider to read.
   QueryProvider sits inside the guard too, so feature data hooks (F1 Roster
   onward) only mount once a session exists. */
export default function EmployerAppLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <RequireEmployer>
      <QueryProvider>
        <PortalProvider>
          <AppShell>{children}</AppShell>
        </PortalProvider>
      </QueryProvider>
    </RequireEmployer>
  );
}
