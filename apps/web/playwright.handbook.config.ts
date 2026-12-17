import { defineConfig } from "@playwright/test";

const baseURL = "http://127.0.0.1:3219";

export default defineConfig({
  testDir: "./handbook-smoke",
  use: { baseURL, trace: "retain-on-failure" },
  webServer: [
    {
      command: "next start --hostname 127.0.0.1 --port 3219",
      url: `${baseURL}/handbook`,
      reuseExistingServer: false,
    },
    {
      command: "next start handbook-smoke/fixture --hostname 127.0.0.1 --port 3220",
      url: "http://127.0.0.1:3220/handbook",
      reuseExistingServer: false,
    },
  ],
});
