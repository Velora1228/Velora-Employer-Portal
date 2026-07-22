"use client";

/* ============================================================================
   TanStack Query is the portals' server-state mechanism. The QueryClient is
   project-wide shared infrastructure; each feature module owns its own query
   KEYS and hooks in its `api/` layer and exposes them only through its barrel.
   So the cache is shared, but its entries are module-scoped — no module reaches
   into another's keys. That keeps server state consistent without coupling
   modules.

   Named `QueryProvider` (portal-neutral): the employer portal is now the second
   consumer (F1 Roster mounts it alongside admin), which is the moment the rename
   off the original admin-only name was reserved for.
   ========================================================================== */

import { useState } from "react";
import {
  QueryClient,
  QueryClientProvider,
} from "@tanstack/react-query";
import { ApiError } from "./client";

function makeQueryClient(): QueryClient {
  return new QueryClient({
    defaultOptions: {
      queries: {
        staleTime: 30_000,
        refetchOnWindowFocus: false,
        retry: (failureCount, error) => {
          // Never retry auth/permission failures; they won't fix themselves.
          if (error instanceof ApiError && [401, 403, 404].includes(error.status)) {
            return false;
          }
          return failureCount < 2;
        },
      },
      mutations: { retry: false },
    },
  });
}

export function QueryProvider({ children }: { children: React.ReactNode }) {
  // One client per browser session, created lazily so it isn't shared across
  // requests on the server.
  const [client] = useState(makeQueryClient);
  return <QueryClientProvider client={client}>{children}</QueryClientProvider>;
}
