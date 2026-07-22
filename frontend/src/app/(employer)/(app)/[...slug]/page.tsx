import Link from "next/link";
import { Compass } from "lucide-react";
import { EmptyState } from "@/components/ui/EmptyState";
import { Button } from "@/components/ui/Button";

/* Placeholder for portal sections outside this build's scope (Portfolio,
   Pipeline, Roster, …). The Operations Dashboard at "/" is the built surface;
   the shell routes here so navigation and search stay coherent. */
export default function SectionPlaceholder() {
  return (
    <div style={{ display: "grid", placeItems: "center", minHeight: "60vh" }}>
      <EmptyState
        icon={Compass}
        title="This section isn’t part of this build"
        description="The Operations Dashboard is the surface built in this pass. Other portal sections are mapped in the information architecture and shaped for a later build."
        action={
          <Link href="/"><Button variant="primary">Back to Operations</Button></Link>
        }
      />
    </div>
  );
}
