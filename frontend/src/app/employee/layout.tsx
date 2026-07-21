import type { Metadata } from "next";
import { EmployeeProvider } from "@/components/providers/EmployeeProvider";

export const metadata: Metadata = {
  title: { default: "Financial wellbeing · Velora", template: "%s · Velora" },
  description:
    "Your financial wellbeing portal — see where you stand, explore a salary advance, and get support from your employer.",
};

export default function EmployeeRootLayout({ children }: { children: React.ReactNode }) {
  return <EmployeeProvider>{children}</EmployeeProvider>;
}
