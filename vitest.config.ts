import { defineConfig } from "vitest/config";

// `npx vitest run` from the repo root runs every TS suite, each with its own config
// (apps/web needs its @/ and @composition aliases and jsdom).
export default defineConfig({
  test: {
    projects: ["packages/composition", "apps/web/vitest.config.ts"],
  },
});
