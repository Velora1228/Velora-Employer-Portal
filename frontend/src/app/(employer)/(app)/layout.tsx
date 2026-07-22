import type { Metadata } from "next";
import { RequireEmployer } from "@/components/auth/RequireEmployer";
import { PortalProvider } from "@/components/providers/PortalProvider";
import { AppShell } from "@/components/shell/AppShell";

export const metadata: Metadata = {
  title: "Operations · Velora",
  description:
    "Employer operations hub for the Velora salary-advance program — portfolio health, approvals, and workforce activity.",
};

/* The authenticated employer surface: RBAC guard → portal context → chrome.
   PortalProvider derives identity from the live session, so it must sit BELOW
   RequireEmployer — which blocks until an authenticated (non-super) user
   exists, guaranteeing a session for the provider to read. */
export default function EmployerAppLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <RequireEmployer>
      <PortalProvider>
        <AppShell>{children}</AppShell>
      </PortalProvider>
    </RequireEmployer>
  );
}
