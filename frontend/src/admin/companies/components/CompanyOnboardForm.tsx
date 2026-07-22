"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { useToast } from "@/admin/shared";
import { useCreateCompany } from "../api";
import s from "./CompanyOnboardForm.module.css";

export function CompanyOnboardForm() {
  const router = useRouter();
  const { notify } = useToast();
  const { mutate, isPending } = useCreateCompany();
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");

  const onSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    mutate(
      { name: name.trim(), email: email.trim() },
      {
        onSuccess: (company) => {
          notify(`${company.name} onboarded — invite sent to ${email.trim()}.`, "success");
          router.push("/admin/companies");
        },
        // Covers both "company failed to create" (raw API error) and the
        // honest partial-failure message thrown by the mutation.
        onError: (err) => notify(err.message, "error"),
      },
    );
  };

  return (
    <form className={s.form} onSubmit={onSubmit}>
      <div className={s.field}>
        <label className={s.label} htmlFor="company-name">Company name</label>
        <input
          id="company-name"
          className={s.input}
          value={name}
          onChange={(e) => setName(e.target.value)}
          placeholder="Acme Corp"
          required
          autoFocus
        />
      </div>

      <div className={s.field}>
        <label className={s.label} htmlFor="admin-email">First administrator email</label>
        <input
          id="admin-email"
          className={s.input}
          type="email"
          autoComplete="off"
          value={email}
          onChange={(e) => setEmail(e.target.value)}
          placeholder="hr@acme.com"
          required
        />
        <p className={s.hint}>
          They’ll receive an email invite to set their password and sign in.
        </p>
      </div>

      <div className={s.actions}>
        <button className={s.submit} type="submit" disabled={isPending}>
          {isPending ? "Onboarding…" : "Onboard company"}
        </button>
      </div>
    </form>
  );
}
