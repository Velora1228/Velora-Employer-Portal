import s from "./PageHeader.module.css";

/* Presentational page header (title + lead) shared by the in-shell pages whose
   headers are byte-identical (home, companies, users). Deliberately dumb: no
   actions, breadcrumbs, badges, or slots — page-specific chrome (e.g. the
   companies "New company" button) composes AROUND this, not inside it. */
export function PageHeader({ title, lead }: { title: string; lead: string }) {
  return (
    <header className={s.header}>
      <h1 className={s.title}>{title}</h1>
      <p className={s.lead}>{lead}</p>
    </header>
  );
}
