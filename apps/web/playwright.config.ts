import { defineConfig } from "@playwright/test";

// These tests drive the real stack: the web app on :3000, the API on :8000 (through the web proxy),
// and Mailpit on :8025 for the emails. Start it first (see COMMANDS.md), then run `npm run e2e`.
export default defineConfig({
  testDir: "./e2e",
  timeout: 60_000,
  expect: { timeout: 10_000 },
  workers: 1, // one clinic at a time keeps the per-IP rate limits (10 sign-in codes a minute) predictable
  retries: 0,
  reporter: [["list"], ["html", { open: "never" }]],
  use: {
    baseURL: process.env.E2E_BASE_URL ?? "http://localhost:3000",
    channel: "chrome", // the installed Chrome; no browser download needed
    headless: true,
    trace: "retain-on-failure",
    screenshot: "only-on-failure",
  },
});
