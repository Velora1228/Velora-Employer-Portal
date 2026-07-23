import js from "@eslint/js";
import tseslint from "typescript-eslint";
import boundaries from "eslint-plugin-boundaries";

/* ============================================================================
   Admin Portal architectural enforcement (Slice 0).

   Scope: this config lints the admin portal (`src/admin/**`, the module code,
   and `src/app/admin/**`, the route composition root) plus the project-wide
   shared infrastructure layer (`src/shared/**`). The existing employer/employee
   mockups are intentionally out of scope so the admin architecture rules never
   fail on pre-existing code.

   Two rules protect the module boundaries we agreed on:

   1. boundaries/dependencies — DEPENDENCY DIRECTION.
        · a feature module may import only `shared` (and its own internals)
        · `shared` may NOT import any feature module (stays domain-agnostic)
        · the route layer (`app`) may import any module (composition root)
      This is what stops the portal degrading into cross-module coupling.

   2. no-restricted-imports — BARREL-ONLY IMPORTS.
        · deep imports into a module (`@/admin/<module>/<anything>`) are banned
        · every cross-module import must go through the public barrel
          (`@/admin/<module>`); internal files use relative paths.
      Internal-ness is therefore automatic: anything not re-exported from a
      module's index is unreachable from outside it. No `internal/` folder
      required — the contract is the barrel.
   ========================================================================== */

export default tseslint.config(
  { ignores: ["node_modules/**", ".next/**", "next-env.d.ts"] },
  {
    files: [
      "src/admin/**/*.{ts,tsx}",
      "src/app/admin/**/*.{ts,tsx}",
      "src/shared/**/*.{ts,tsx}",
    ],
    extends: [js.configs.recommended, ...tseslint.configs.recommended],
    plugins: { boundaries },
    settings: {
      // boundaries classifies an import by resolving it to a file, so the `@/`
      // path alias MUST resolve — otherwise every aliased import is "unknown"
      // and the dependency rules silently pass. This resolver reads tsconfig
      // paths (`@/* -> ./src/*`) so `@/admin/companies` maps to a real element.
      "import/resolver": {
        typescript: { project: "./tsconfig.json" },
      },
      "boundaries/elements": [
        // Project-wide infra. Listed first; its pattern does not overlap the
        // admin patterns below, but keeping it explicit documents the layering.
        { type: "project-shared", pattern: "src/shared" },
        { type: "app", pattern: "src/app/admin" },
        { type: "shared", pattern: "src/admin/shared" },
        { type: "feature", pattern: "src/admin/*", capture: ["moduleName"] },
      ],
    },
    rules: {
      "boundaries/dependencies": [
        "error",
        {
          default: "disallow",
          policies: [
            // Route layer (composition root) may import anything.
            {
              from: { element: { type: "app" } },
              allow: {
                to: {
                  element: [
                    { type: "app" },
                    { type: "shared" },
                    { type: "feature" },
                    { type: "project-shared" },
                  ],
                },
              },
            },
            // Project-wide shared infra is self-contained: it may import only
            // itself, never a portal (admin shared / feature / app). This is the
            // static guarantee that no dependency cycle can form back into a
            // portal.
            {
              from: { element: { type: "project-shared" } },
              allow: { to: { element: { type: "project-shared" } } },
            },
            // admin shared → admin shared or project-wide shared (never a
            // feature; stays domain-agnostic).
            {
              from: { element: { type: "shared" } },
              allow: {
                to: { element: [{ type: "shared" }, { type: "project-shared" }] },
              },
            },
            // feature → admin shared, project-wide shared, or its OWN module.
            {
              from: { element: { type: "feature" } },
              allow: {
                to: {
                  element: [
                    { type: "shared" },
                    { type: "project-shared" },
                    {
                      type: "feature",
                      captured: { moduleName: "{{from.captured.moduleName}}" },
                    },
                  ],
                },
              },
            },
          ],
        },
      ],
      "no-restricted-imports": [
        "error",
        {
          patterns: [
            {
              group: ["@/admin/*/*"],
              message:
                "Import a module only through its public barrel (@/admin/<module>). Deep imports break the module boundary.",
            },
            {
              group: ["@/shared/*"],
              message:
                "Import project-wide shared infra only through its barrel (@/shared). Deep imports break the boundary.",
            },
          ],
        },
      ],
      // Pragmatic: allow intentional escape hatches with an inline reason.
      "@typescript-eslint/no-explicit-any": "warn",
    },
  },
);
