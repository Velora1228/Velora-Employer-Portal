/* ============================================================================
   `companies/` module — PUBLIC API.

   Read (Slice 1): the companies list + its home summary.
   Write (Slice 2): the onboarding form (create company + invite first admin).
   Internal files are reached only through this barrel.
   ========================================================================== */

export { CompaniesList } from "./components/CompaniesList";
export { CompaniesSummary } from "./CompaniesSummary";
export { CompanyOnboardForm } from "./components/CompanyOnboardForm";
