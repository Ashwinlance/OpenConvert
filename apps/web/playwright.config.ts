import { defineConfig, devices } from "@playwright/test";
import os from "node:os";
import path from "node:path";
import { fileURLToPath } from "node:url";
const __dirname = path.dirname(fileURLToPath(import.meta.url));

// The e2e suite runs the REAL server (real queue, real engines) serving the built UI (`npm run build` first).
const root = path.resolve(__dirname, "../..");
const port = Number(process.env.OC_E2E_PORT ?? 8799);
const dataDir = path.join(os.tmpdir(), `openconvert-e2e-${process.pid}`);
const python = process.env.PYTHON ?? "python";
const sep = process.platform === "win32" ? ";" : ":";

// OC_E2E_URL: test an already-running server instead (e.g. the frozen desktop sidecar); OC_E2E_TOKEN: desktop token
const external = process.env.OC_E2E_URL;

export default defineConfig({
  testDir: "./e2e",
  timeout: 90_000,
  expect: { timeout: 60_000 },
  fullyParallel: false,
  workers: 1,
  reporter: [["list"]],
  globalSetup: "./e2e/global-setup.ts",
  use: { baseURL: external ?? `http://127.0.0.1:${port}`, trace: "retain-on-failure", acceptDownloads: true },
  projects: [
    { name: "desktop", use: { ...devices["Desktop Chrome"] } },
    { name: "mobile", use: { ...devices["Pixel 7"] }, grep: /@mobile/ },
  ],
  webServer: external ? undefined : {
    command: `${python} -m openconvert_server --port ${port} --static "${path.join(__dirname, "dist")}" --data-dir "${dataDir}"`,
    url: `http://127.0.0.1:${port}/api/v1/health`,
    reuseExistingServer: false,
    timeout: 60_000,
    env: {
      PYTHONPATH: [path.join(root, "packages/core/src"), path.join(root, "apps/server/src")].join(sep),
      OPENCONVERT_SERVER_RETENTION_S: "600",
    },
  },
});
