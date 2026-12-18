import { defineConfig } from "@playwright/test";

export default defineConfig({
  testDir: "./e2e",
  testMatch: /first-ten\.spec\.ts/,
  timeout: 120_000,
  fullyParallel: false,
  reporter: [["list"]],
  outputDir: "./test-results/first-ten",
  use: {
    baseURL: "http://127.0.0.1:3202",
    ...(process.platform === "win32" ? { channel: "msedge" } : {}),
    trace: "retain-on-failure",
  },
  // Runs against the production build (npx next build first): the dev HMR
  // environment did not hydrate the client dashboard in this workspace.
  webServer: {
    command: "npx next start -p 3202",
    url: "http://127.0.0.1:3202/api/first-ten/vehicles",
    reuseExistingServer: true,
    timeout: 180_000,
  },
  projects: [
    { name: "desktop", use: { viewport: { width: 1440, height: 1000 } } },
    { name: "mobile", use: { viewport: { width: 390, height: 844 }, isMobile: true } },
  ],
});
