import type { Metadata } from "next";
import { AdminQueryProvider, AuthProvider } from "@/shared";
import { ToastProvider } from "@/admin/shared";

export const metadata: Metadata = {
  title: { default: "Admin console · Velora", template: "%s · Velora Admin" },
  description: "Velora internal operations console.",
  robots: { index: false, follow: false },
};

/* Top-level admin providers, shared by BOTH route groups:
   · (auth) — the login screen, which needs AuthProvider to sign in
   · (app)  — the guarded console
   Order matters: the query cache wraps auth so authed hooks can use it; the
   toast queue is outermost-visible so any screen can notify. */
export default function AdminRootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <AdminQueryProvider>
      <AuthProvider>
        <ToastProvider>{children}</ToastProvider>
      </AuthProvider>
    </AdminQueryProvider>
  );
}
