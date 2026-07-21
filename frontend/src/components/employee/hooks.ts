"use client";

/* ============================================================================
   Per-surface data hooks — the boundary between app state (EmployeeProvider)
   and domain data (the lib getters).

   Each hook reads scenario/stale/uiState/reload from the provider and returns
   the surface's typed view model plus the shared loading state. This is the
   ONE place to change when the live FastAPI employee API arrives: each
   `useMemo(getX(...))` becomes an async fetch / React Query call returning the
   same view-model shape. No screen and no provider changes.
   ========================================================================== */

import { useMemo } from "react";
import { useEmployee, type EmployeeUIState } from "@/components/providers/EmployeeProvider";
import {
  getEmployeeDashboardData, getEmployeeAdvancesData, getEmployeeEligibility,
  getEmployeeRequestContext, getEmployeeNotifications, getEmployeeDocuments,
  getEmployeeProfile, getHelpContent,
} from "@/lib/employee/fixtures";
import type {
  EmployeeDashboardData, EmployeeAdvancesData, EmployeeEligibility, RequestContext,
  EmployeeNotificationsData, EmployeeDocumentsData, EmployeeProfileView, EmployeeHelpData,
} from "@/lib/employee/types";

export interface SurfaceData<T> {
  data: T;
  uiState: EmployeeUIState;
  reload: () => void;
}

function useSurface<T>(select: (scenario: ReturnType<typeof useEmployee>["scenario"], stale: boolean) => T): SurfaceData<T> {
  const { scenario, stale, uiState, reload } = useEmployee();
  const data = useMemo(() => select(scenario, stale), [select, scenario, stale]);
  return { data, uiState, reload };
}

export function useEmployeeDashboard(): SurfaceData<EmployeeDashboardData> {
  return useSurface(getEmployeeDashboardData);
}
export function useEmployeeAdvances(): SurfaceData<EmployeeAdvancesData> {
  return useSurface(getEmployeeAdvancesData);
}
export function useEmployeeEligibility(): SurfaceData<EmployeeEligibility> {
  return useSurface(getEmployeeEligibility);
}
export function useEmployeeRequestContext(): SurfaceData<RequestContext> {
  return useSurface(getEmployeeRequestContext);
}
export function useEmployeeNotifications(): SurfaceData<EmployeeNotificationsData> {
  return useSurface(getEmployeeNotifications);
}
export function useEmployeeDocuments(): SurfaceData<EmployeeDocumentsData> {
  return useSurface(getEmployeeDocuments);
}
export function useEmployeeProfile(): SurfaceData<EmployeeProfileView> {
  return useSurface(getEmployeeProfile);
}
export function useEmployeeHelp(): SurfaceData<EmployeeHelpData> {
  return useSurface(getHelpContent);
}

/** Convenience for the top-bar bell: unread action + notification counts. */
export function useUnreadCounts(): { unread: number; actions: number } {
  const { data } = useEmployeeNotifications();
  return {
    unread: data.notifications.filter((n) => !n.read).length,
    actions: data.notifications.filter((n) => n.actionRequired).length,
  };
}
