import { defineConfig } from "@playwright/test";

export default defineConfig({
  testDir: "./tests",
  timeout: 45000,
  workers: 1,
  use: {
    baseURL: "http://127.0.0.1:5174",
    channel: process.env.E2E_BROWSER_CHANNEL || undefined,
    screenshot: "only-on-failure",
    trace: "retain-on-failure",
  },
  webServer: [
    {
      command:
        "uv run --project ../backend uvicorn options_platform.main:app --host 127.0.0.1 --port 8765",
      url: "http://127.0.0.1:8765/api/v1/health",
      env: {
        OPTIONS_ENVIRONMENT: "test",
        OPTIONS_DATABASE_PATH: "test-results/research.sqlite3",
      },
      reuseExistingServer: false,
    },
    {
      command: "npm run dev -- --port 5174 --bypass-lock",
      url: "http://127.0.0.1:5174",
      env: { API_TARGET: "http://127.0.0.1:8765" },
      reuseExistingServer: false,
    },
  ],
});
