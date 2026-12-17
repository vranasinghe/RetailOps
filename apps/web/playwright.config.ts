import path from "node:path";

import { defineConfig, devices } from "@playwright/test";

const webRoot = __dirname;
const repoRoot = path.resolve(webRoot, "../..");

export default defineConfig({
  testDir: "./e2e",
  timeout: 90_000,
  expect: { timeout: 20_000 },
  fullyParallel: false,
  workers: 1,
  retries: 0,
  use: {
    baseURL: "http://127.0.0.1:3010",
    ...(process.env.RETAILOPS_E2E_CHROME === "1" ? { channel: "chrome" } : {}),
    trace: "retain-on-failure",
  },
  projects: [
    { name: "desktop", use: { ...devices["Desktop Chrome"], viewport: { width: 1280, height: 800 } } },
    { name: "mobile", use: { ...devices["Desktop Chrome"], viewport: { width: 390, height: 844 } } },
  ],
  webServer: [
    {
      command: "uv run python apps/web/e2e/serve_api.py",
      cwd: repoRoot,
      url: "http://127.0.0.1:8010/health/live",
      reuseExistingServer: false,
      timeout: 180_000,
    },
    {
      command: "npm run dev -- --port 3010",
      cwd: webRoot,
      url: "http://127.0.0.1:3010/login",
      reuseExistingServer: false,
      timeout: 180_000,
      env: {
        ...process.env,
        RETAILOPS_API_ORIGIN: "http://127.0.0.1:8010",
      },
    },
  ],
});
