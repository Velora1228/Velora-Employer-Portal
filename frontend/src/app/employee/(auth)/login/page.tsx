"use client";

/* Employee sign-in SCREEN. Visual only — authentication is integrated later by
   another contributor. `onSubmit` currently just routes into the portal; the
   `// TODO: real auth` below is the single seam where a real sign-in call goes. */

import { useRouter } from "next/navigation";
import { useState } from "react";
import s from "./login.module.css";

export default function EmployeeLoginPage() {
  const router = useRouter();
  const [email, setEmail] = useState("");

  const onSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    // TODO: real auth — exchange credentials for a session, then redirect.
    router.push("/employee");
  };

  return (
    <div className={s.screen}>
      <div className={s.card}>
        <div className={s.brand}>
          <span className={s.mark} aria-hidden>V</span>
          <span className={s.wordmark}>Velora</span>
        </div>

        <h1 className={s.title}>Welcome back</h1>
        <p className={s.sub}>
          Sign in to your financial wellbeing portal — provided by your employer to help when you need it.
        </p>

        <form onSubmit={onSubmit}>
          <div className={s.field}>
            <label className={s.label} htmlFor="email">Work email</label>
            <input
              id="email"
              className={s.input}
              type="email"
              autoComplete="email"
              placeholder="you@company.com"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
            />
          </div>
          <button className={s.submit} type="submit">Continue</button>
        </form>

        <p className={s.note}>
          Preview — sign-in isn’t required yet. Select <strong>Continue</strong> to explore the portal.
        </p>

        <p className={s.foot}>Velora · Employee portal</p>
      </div>
    </div>
  );
}
