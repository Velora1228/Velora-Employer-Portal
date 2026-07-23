/* ============================================================================
   `ml/` module — PUBLIC API.

   Read-only model registry (this slice): list model versions + view a
   version's metadata and metrics. Lifecycle actions (train/create/promote/
   retire/calibrate) are deferred to later slices and are NOT exported here.
   ========================================================================== */

export { ModelRegistry } from "./components/ModelRegistry";
export { MlSummary } from "./MlSummary";
