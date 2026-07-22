import type { Metadata } from "next";
import { PageHeader } from "@/admin/shared";
import { UsersList } from "@/admin/users";
import s from "./users.module.css";

export const metadata: Metadata = { title: "Users" };

export default function UsersPage() {
  return (
    <div className={s.page}>
      <PageHeader title="Users" lead="All platform users across companies." />
      <UsersList />
    </div>
  );
}
