import { defineConfig, devices } from '@playwright/test'

// E2E runs against the Vite dev server in mock-API mode (VITE_API_MOCK=1) until the backend
// auth module (WO-003) has passed qa. JUnit goes to reports/junit-fe-e2e.xml (PD-19).
// Parallel runs (several agents) can isolate themselves with PW_PORT / PW_OUTPUT_DIR / PW_JUNIT_FILE.
const PORT = Number(process.env.PW_PORT ?? 5174)
const OUTPUT_DIR = process.env.PW_OUTPUT_DIR ?? '../test-results'
const JUNIT_FILE = process.env.PW_JUNIT_FILE ?? '../reports/junit-fe-e2e.xml'

// QA-D-063 (WO-231): role-loop and multi-context cases were cut to one role per case; the per-test budget is raised from the default 30 s
// to 60 s and the worker count is capped so a loaded machine (8 parallel browsers) no longer pushes a login-heavy case over the limit.
// Assertions are unchanged. PW_WORKERS overrides the cap.
const WORKERS = Number(process.env.PW_WORKERS ?? 6)

export default defineConfig({
  testDir: '../tests/frontend/e2e',
  timeout: 60_000,
  workers: WORKERS,
  outputDir: OUTPUT_DIR,
  fullyParallel: true,
  forbidOnly: true,
  reporter: [['list'], ['junit', { outputFile: JUNIT_FILE }]],
  use: {
    baseURL: `http://127.0.0.1:${PORT}`,
    trace: 'retain-on-failure',
    locale: 'ko-KR',
  },
  webServer: {
    command: `npx vite --port ${PORT} --strictPort --host 127.0.0.1`,
    url: `http://127.0.0.1:${PORT}/login`,
    reuseExistingServer: false,
    env: { VITE_API_MOCK: '1' },
    timeout: 60_000,
  },
  projects: [
    { name: 'desktop-chromium', use: { ...devices['Desktop Chrome'], viewport: { width: 1280, height: 800 } } },
    {
      name: 'mobile-chromium',
      // Chromium-only mobile emulation (approved browser set); 390x844 viewport, touch enabled.
      use: { ...devices['Desktop Chrome'], viewport: { width: 390, height: 844 }, hasTouch: true, isMobile: true },
    },
  ],
})
