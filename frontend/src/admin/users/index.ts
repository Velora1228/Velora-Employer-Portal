/* ============================================================================
   `users/` module — PUBLIC API.

   Slice 3 (read-only): the platform-wide users list. Internal files (api,
   components) are reached only through this barrel. Mutations (invite, role
   change, deactivate, reset) are intentionally not here yet.
   ========================================================================== */

export { UsersList } from "./components/UsersList";
export { UsersSummary } from "./UsersSummary";
