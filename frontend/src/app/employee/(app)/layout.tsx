import { EmployeeShell } from "@/components/employee/shell/EmployeeShell";

export default function EmployeeAppLayout({ children }: { children: React.ReactNode }) {
  return <EmployeeShell>{children}</EmployeeShell>;
}
