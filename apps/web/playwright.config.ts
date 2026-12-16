import { defineConfig } from "@playwright/test";

export default defineConfig({
  testDir: "./e2e",
  timeout: 45_000,
  fullyParallel: true,
  reporter: [["list"]],
  use: {
    baseURL: "http://127.0.0.1:3199",
    ...(process.platform === "win32" ? { channel: "msedge" } : {}),
    trace: "retain-on-failure",
  },
  // site.spec uses the ledger preview; ownership-journey.spec uses the ownership app.
  webServer: [
    {
      command: "npm run start -- -p 3199",
      url: "http://127.0.0.1:3199",
      reuseExistingServer: true,
      timeout: 120_000,
    },
    {
      command: "node single-car-ownership.mjs -p 3198",
      url: "http://127.0.0.1:3198",
      reuseExistingServer: true,
      timeout: 120_000,
    },
  ],
  projects: [
    { name: "desktop", use: { viewport: { width: 1440, height: 1000 } } },
    { name: "mobile", use: { viewport: { width: 390, height: 844 }, isMobile: true } },
  ],
});
