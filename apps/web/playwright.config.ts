import { defineConfig, devices } from "@playwright/test";

// End-to-end tests against the real stack: compose services + API + worker must be running
// (`make up migrate seed`, `make api`, `make worker`). Playwright starts the web dev server.
// Locally the installed Google Chrome is used (PW_CHANNEL=chrome); CI installs Chromium.
export default defineConfig({
  testDir: "e2e",
  timeout: 120_000,
  expect: { timeout: 15_000 },
  retries: process.env.CI ? 1 : 0,
  reporter: process.env.CI ? [["list"], ["html", { open: "never" }]] : "list",
  use: {
    baseURL: "http://localhost:5173",
    trace: "retain-on-failure",
    screenshot: "only-on-failure",
  },
  projects: [
    {
      name: "chromium",
      use: { ...devices["Desktop Chrome"], channel: process.env.PW_CHANNEL || undefined },
    },
  ],
  webServer: {
    command: "pnpm dev --strictPort",
    url: "http://localhost:5173",
    reuseExistingServer: !process.env.CI,
  },
});
