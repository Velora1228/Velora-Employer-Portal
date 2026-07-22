import type { Metadata } from "next";
import { PortalProvider } from "@/components/providers/PortalProvider";
import { AppShell } from "@/components/shell/AppShell";

export const metadata: Metadata = {
  title: "Operations · Velora",
  description:
    "Employer operations hub for the Velora salary-advance program — portfolio health, approvals, and workforce activity.",
};

/* Employer route group: owns the employer chrome (PortalProvider + AppShell).
   Moved out of the app root so the admin portal (src/app/admin) no longer
   renders nested inside the employer shell. Structural only — no auth changes. */
export default function EmployerLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <PortalProvider>
      <AppShell>{children}</AppShell>
    </PortalProvider>
  );
}
