"use client";

/* ============================================================================
   Employer sign-in. Real auth via the shared AuthProvider (POST /auth/login)
   and its three branches:
     · authenticated           → routed by role (below)
     · mfa_required            → 6-digit code, POST /auth/mfa/verify
     · password_reset_required → new password, forced-reset (the first login of
                                 a company_admin invited via the admin portal)
   Role routing: a super_admin is sent to /admin (their console); any tenant
   user lands on the employer dashboard (/). The route effect handles the
   redirect once the session resolves, so every branch funnels through it.
   ========================================================================== */

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { useAuth, ApiError } from "@/shared";
import s from "./login.module.css";

type Step = "credentials" | "mfa" | "reset";

export default function EmployerLoginPage() {
  const router = useRouter();
  const { status, user, login, verifyMfa, completeForcedReset } = useAuth();

  const [step, setStep] = useState<Step>("credentials");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [code, setCode] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [mfaToken, setMfaToken] = useState("");
  const [resetToken, setResetToken] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  // Once a session exists, leave the login screen — routed by role.
  useEffect(() => {
    if (status === "authenticated" && user) {
      router.replace(user.isSuperAdmin ? "/admin" : "/");
    }
  }, [status, user, router]);

  function toMessage(e: unknown): string {
    if (e instanceof ApiError) {
      if (e.status === 401) return "Incorrect email or password.";
      return e.message;
    }
    return "Something went wrong. Please try again.";
  }

  const submitCredentials = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setBusy(true);
    try {
      const outcome = await login(email, password);
      if (outcome.kind === "mfa_required") {
        setMfaToken(outcome.mfaToken);
        setStep("mfa");
      } else if (outcome.kind === "password_reset_required") {
        setResetToken(outcome.resetToken);
        setStep("reset");
      }
      // "authenticated" → the route effect redirects by role.
    } catch (e) {
      setError(toMessage(e));
    } finally {
      setBusy(false);
    }
  };

  const submitMfa = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setBusy(true);
    try {
      await verifyMfa(mfaToken, code);
      // route effect redirects
    } catch (e) {
      setError(e instanceof ApiError ? "That code didn't match. Try again." : toMessage(e));
    } finally {
      setBusy(false);
    }
  };

  const submitReset = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setBusy(true);
    try {
      await completeForcedReset(resetToken, newPassword);
      // route effect redirects
    } catch (e) {
      setError(toMessage(e));
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className={s.screen}>
      <div className={s.card}>
        <div className={s.brand}>
          <span className={s.mark} aria-hidden>V</span>
          <span className={s.wordmark}>Velora</span>
        </div>

        {step === "credentials" && (
          <>
            <h1 className={s.title}>Employer portal</h1>
            <p className={s.sub}>Sign in to manage your salary-advance program.</p>
            <form onSubmit={submitCredentials}>
              <div className={s.field}>
                <label className={s.label} htmlFor="email">Email</label>
                <input
                  id="email" className={s.input} type="email" autoComplete="username"
                  value={email} onChange={(e) => setEmail(e.target.value)}
                  placeholder="you@company.com" required autoFocus
                />
              </div>
              <div className={s.field}>
                <label className={s.label} htmlFor="password">Password</label>
                <input
                  id="password" className={s.input} type="password" autoComplete="current-password"
                  value={password} onChange={(e) => setPassword(e.target.value)} required
                />
              </div>
              {error && <p className={s.error} role="alert">{error}</p>}
              <button className={s.submit} type="submit" disabled={busy}>
                {busy ? "Signing in…" : "Sign in"}
              </button>
            </form>
          </>
        )}

        {step === "mfa" && (
          <>
            <h1 className={s.title}>Two-factor code</h1>
            <p className={s.sub}>Enter the 6-digit code from your authenticator app.</p>
            <form onSubmit={submitMfa}>
              <div className={s.field}>
                <label className={s.label} htmlFor="code">Authentication code</label>
                <input
                  id="code" className={s.input} inputMode="numeric" autoComplete="one-time-code"
                  value={code} onChange={(e) => setCode(e.target.value)}
                  placeholder="123456" required autoFocus
                />
              </div>
              {error && <p className={s.error} role="alert">{error}</p>}
              <button className={s.submit} type="submit" disabled={busy}>
                {busy ? "Verifying…" : "Verify"}
              </button>
            </form>
          </>
        )}

        {step === "reset" && (
          <>
            <h1 className={s.title}>Set a new password</h1>
            <p className={s.sub}>Your account requires a new password before continuing.</p>
            <form onSubmit={submitReset}>
              <div className={s.field}>
                <label className={s.label} htmlFor="newPassword">New password</label>
                <input
                  id="newPassword" className={s.input} type="password" autoComplete="new-password"
                  value={newPassword} onChange={(e) => setNewPassword(e.target.value)}
                  required autoFocus
                />
              </div>
              {error && <p className={s.error} role="alert">{error}</p>}
              <button className={s.submit} type="submit" disabled={busy}>
                {busy ? "Saving…" : "Set password & continue"}
              </button>
            </form>
          </>
        )}

        <p className={s.foot}>Velora · Employer portal</p>
      </div>
    </div>
  );
}
