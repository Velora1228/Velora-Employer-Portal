"use client";

/* ============================================================================
   Super-admin sign-in. Real auth, wired to POST /auth/login and its three
   branches (Slice 0):
     · authenticated           → into the console
     · mfa_required            → show a code field, POST /auth/mfa/verify
     · password_reset_required → show a new-password field, forced-reset
   On success the guard on the (app) group takes over.
   ========================================================================== */

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { useAuth, ApiError } from "@/admin/shared";
import s from "./login.module.css";

type Step = "credentials" | "mfa" | "reset";

export default function AdminLoginPage() {
  const router = useRouter();
  const { status, login, verifyMfa, completeForcedReset } = useAuth();

  const [step, setStep] = useState<Step>("credentials");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [code, setCode] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [mfaToken, setMfaToken] = useState("");
  const [resetToken, setResetToken] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  // Already signed in → leave the login screen.
  useEffect(() => {
    if (status === "authenticated") router.replace("/admin");
  }, [status, router]);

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
      if (outcome.kind === "authenticated") {
        router.replace("/admin");
      } else if (outcome.kind === "mfa_required") {
        setMfaToken(outcome.mfaToken);
        setStep("mfa");
      } else {
        setResetToken(outcome.resetToken);
        setStep("reset");
      }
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
      router.replace("/admin");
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
      router.replace("/admin");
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
            <h1 className={s.title}>Admin console</h1>
            <p className={s.sub}>Sign in with your Velora platform-administrator account.</p>
            <form onSubmit={submitCredentials}>
              <div className={s.field}>
                <label className={s.label} htmlFor="email">Email</label>
                <input
                  id="email" className={s.input} type="email" autoComplete="username"
                  value={email} onChange={(e) => setEmail(e.target.value)}
                  placeholder="you@velora.com" required autoFocus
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

        <p className={s.foot}>Velora · Internal admin console</p>
      </div>
    </div>
  );
}
