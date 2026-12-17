import { defineConfig } from "@playwright/test";

const baseURL = "http://127.0.0.1:3219";

export default defineConfig({
  testDir: "./handbook-smoke",
  use: { baseURL, trace: "retain-on-failure" },
  webServer: {
    command: "next build && next start --hostname 127.0.0.1 --port 3219",
    env: { CARAUTOPSY_HANDBOOK_SMOKE: "1" },
    url: `${baseURL}/handbook`,
    reuseExistingServer: false,
    timeout: 300_000,
  },
});
