import { AuthProvider } from "@/shared";

/* Employer portal root: the session boundary. It wraps BOTH the authenticated
   app group ((app)) and the login screen ((auth)) so useAuth() is available to
   each. The chrome (PortalProvider + AppShell) and the RBAC guard live one level
   down in (app)/layout; the login screen under (auth) renders bare (no shell).
   Structural home only — no auth logic here. */
export default function EmployerLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return <AuthProvider>{children}</AuthProvider>;
}
