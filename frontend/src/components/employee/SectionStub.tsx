"use client";

import { useRouter } from "next/navigation";
import {
  Hammer, Compass, Wallet, ShieldCheck, Bell, FileText, UserRound, LifeBuoy, LayoutDashboard,
} from "lucide-react";
import { EmptyState } from "@/components/ui/EmptyState";
import { Button } from "@/components/ui/Button";

/* Icons resolved from a string key so server page shims never pass a component
   (a function) across the server→client boundary. */
const ICONS = {
  hammer: Hammer, compass: Compass, wallet: Wallet, shield: ShieldCheck, bell: Bell,
  documents: FileText, request: FileText, profile: UserRound, help: LifeBuoy, dashboard: LayoutDashboard,
} as const;

export type StubIcon = keyof typeof ICONS;

/** Placeholder used while sections are being built out incrementally. */
export function SectionStub({ title, description, icon = "hammer" }: { title: string; description: string; icon?: StubIcon }) {
  const router = useRouter();
  const Icon = ICONS[icon];
  return (
    <EmptyState
      icon={Icon}
      title={title}
      description={description}
      action={<Button variant="secondary" onClick={() => router.push("/employee")}>Back to dashboard</Button>}
    />
  );
}
