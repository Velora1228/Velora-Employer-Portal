/* ============================================================================
   `companies/` module — PUBLIC API.

   Slice 1 (read-only): the companies list surface + its home summary. Internal
   files (api, types, components) are reached only through this barrel. Detail
   and mutations are intentionally not here yet.
   ========================================================================== */

export { CompaniesList } from "./components/CompaniesList";
export { CompaniesSummary } from "./CompaniesSummary";
