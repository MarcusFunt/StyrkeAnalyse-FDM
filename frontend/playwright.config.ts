import { defineConfig, devices } from "@playwright/test";
import path from "node:path";

const frontendDirectory = process.cwd();

export default defineConfig({
  testDir: "./e2e",
  fullyParallel: false,
  workers: 1,
  retries: process.env.CI ? 1 : 0,
  reporter: process.env.CI ? "github" : "list",
  use: {
    baseURL: "http://127.0.0.1:8012",
    trace: "retain-on-failure",
  },
  projects: [
    {
      name: "desktop-chromium",
      use: { ...devices["Desktop Chrome"] },
      testMatch: /(?:gui|trend-review|catalog-review|loadrig)\.spec\.ts/,
    },
    {
      name: "mobile-chromium",
      use: { ...devices["Pixel 7"] },
      testMatch: /mobile\.spec\.ts/,
    },
  ],
  webServer: {
    command: "uv run --project .. python ../scripts/run_e2e_stack.py",
    url: "http://127.0.0.1:8012/api/health",
    reuseExistingServer: false,
    timeout: 60_000,
    env: {
      FDM_GUI_HOST: "127.0.0.1",
      FDM_GUI_PORT: "8012",
      FDM_GUI_STATIC_DIR: path.join(frontendDirectory, "dist"),
      FDM_GUI_DATA_DIR: path.join(frontendDirectory, ".playwright-data"),
      FDM_RUNNER_HOST: "127.0.0.1",
      FDM_RUNNER_PORT: "8021",
      FDM_RUNNER_URL: "http://127.0.0.1:8021",
      FDM_RUNNER_DATA_DIR: path.join(frontendDirectory, ".playwright-data"),
      FDM_EXPERIMENTAL_REDUCTION_IMAGE:
        process.env.FDM_EXPERIMENTAL_REDUCTION_IMAGE ?? "styrkeanalyse-fdm:exp-reduction",
      ...(process.env.FDM_PUBLISHED_SOURCE_FILE
        ? { FDM_PUBLISHED_SOURCE_FILE: process.env.FDM_PUBLISHED_SOURCE_FILE }
        : {}),
      ...(process.env.FDM_PUBLISHED_SPECIMEN_ID
        ? { FDM_PUBLISHED_SPECIMEN_ID: process.env.FDM_PUBLISHED_SPECIMEN_ID }
        : {}),
      ...(process.env.FDM_PUBLISHED_LAYER_HEIGHT_MM
        ? { FDM_PUBLISHED_LAYER_HEIGHT_MM: process.env.FDM_PUBLISHED_LAYER_HEIGHT_MM }
        : {}),
    },
  },
});
