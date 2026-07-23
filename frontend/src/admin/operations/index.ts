/* ============================================================================
   `operations/` module — PUBLIC API.

   Read-only operational status (this slice): answers "does the platform need
   attention right now?" via monitoring alerts + label-pipeline coverage.
   Maintenance actions (recompute / label-generate / monitoring-evaluate) are a
   later slice and are NOT exported here.
   ========================================================================== */

export { OperationsStatus } from "./components/OperationsStatus";
export { OperationsSummary } from "./OperationsSummary";
