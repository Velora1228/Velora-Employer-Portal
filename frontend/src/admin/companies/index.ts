/* ============================================================================
   `companies/` module — PUBLIC API.

   Reserved in Slice 0 so the module boundary and the nav slot exist, but no
   surface is wired yet. Slice 1 fills this in: the api/ layer (query hooks +
   keys over GET /companies and GET /companies/{id}), view-models, components,
   and routes — all exported through THIS barrel and nothing else.

   Slice 1 also adds `CompaniesSummary`, the module's contribution to the
   operational home. The home will import it from here (static composition
   through the public barrel), never from an internal path.
   ========================================================================== */

/** Canonical route base for this module (used by nav + cross-links). */
export const COMPANIES_ROUTE = "/admin/companies";
