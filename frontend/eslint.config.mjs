import js from "@eslint/js";
import tseslint from "typescript-eslint";
import boundaries from "eslint-plugin-boundaries";

/* ============================================================================
   Admin Portal architectural enforcement (Slice 0).

   Scope: this config lints ONLY the admin portal (`src/admin/**`, the module
   code, and `src/app/admin/**`, the route composition root). The existing
   employer/employee mockups are intentionally out of scope so the admin
   architecture rules never fail on pre-existing code.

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
    files: ["src/admin/**/*.{ts,tsx}", "src/app/admin/**/*.{ts,tsx}"],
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
                  element: [{ type: "app" }, { type: "shared" }, { type: "feature" }],
                },
              },
            },
            // shared → shared only (stays domain-agnostic; never a feature).
            {
              from: { element: { type: "shared" } },
              allow: { to: { element: { type: "shared" } } },
            },
            // feature → shared, or its OWN module (same captured moduleName).
            {
              from: { element: { type: "feature" } },
              allow: {
                to: {
                  element: [
                    { type: "shared" },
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
          ],
        },
      ],
      // Pragmatic: allow intentional escape hatches with an inline reason.
      "@typescript-eslint/no-explicit-any": "warn",
    },
  },
);
