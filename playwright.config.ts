import { defineConfig } from "@playwright/test";

const python =
  process.env.PYTHON_EXECUTABLE ||
  (process.platform === "win32"
    ? ".venv/Scripts/python.exe"
    : ".venv/bin/python");
export default defineConfig({
  testDir: "./e2e",
  fullyParallel: false,
  workers: 1,
  timeout: 45_000,
  use: {
    baseURL: "http://127.0.0.1:8765",
    browserName: "chromium",
    trace: "retain-on-failure",
    video: "on",
  },
  webServer: {
    command: `"${python}" -m backend.tests.e2e_server`,
    url: "http://127.0.0.1:8765/api/health",
    timeout: 30_000,
    reuseExistingServer: false,
  },
});
