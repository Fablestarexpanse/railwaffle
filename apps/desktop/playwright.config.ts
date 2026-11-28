import { defineConfig } from "@playwright/test";
import { fileURLToPath } from "node:url";

const out = fileURLToPath(new URL(`./e2e-out/run-${process.pid}`, import.meta.url));
export default defineConfig({
  testDir: "e2e",
  timeout: 120_000,
  workers: 1,
  use: { baseURL: "http://localhost:1420", viewport: { width: 1440, height: 900 } },
  webServer: [
    { command: `uv run --project ../../core rw rpc --http 8765`, port: 8765, reuseExistingServer: false,
      env: { RW_PROJECT_ROOT: out }, timeout: 120_000 },
    { command: "npm run dev", port: 1420, reuseExistingServer: false, timeout: 120_000 },
  ],
});
