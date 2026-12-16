import { defineConfig } from "@playwright/test";

// DACH-012 live ledger acceptance: starts the real Python API + web server
// via the single-command launcher (reuses already-running services if present).
export default defineConfig({
  testDir: "./e2e-dach012",
  timeout: 180_000,
  fullyParallel: false,
  workers: 1,
  reporter: [["list"]],
  use: {
    baseURL: "http://127.0.0.1:3199",
    trace: "retain-on-failure",
  },
  webServer: {
    command: "npm run live -- --web-port 3199 --api-port 3212",
    url: "http://127.0.0.1:3199/ledger",
    reuseExistingServer: true,
    timeout: 180_000,
  },
  projects: [
    { name: "desktop", use: { viewport: { width: 1440, height: 1000 } } },
    { name: "mobile", use: { viewport: { width: 390, height: 844 }, isMobile: true } },
  ],
});
