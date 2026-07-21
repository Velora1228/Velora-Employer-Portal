import type { Metadata } from "next";
import { PortalProvider } from "@/components/providers/PortalProvider";
import { AppShell } from "@/components/shell/AppShell";

export const metadata: Metadata = {
  title: "Operations · Velora",
  description:
    "Employer operations hub for the Velora salary-advance program — portfolio health, approvals, and workforce activity.",
};

export default function EmployerLayout({
  children,
}: Readonly<{ children: React.ReactNode }>) {
  return (
    <PortalProvider>
      <AppShell>{children}</AppShell>
    </PortalProvider>
  );
}
