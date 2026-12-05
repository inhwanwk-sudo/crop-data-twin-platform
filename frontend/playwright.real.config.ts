import { defineConfig, devices } from '@playwright/test'

// Real-backend login E2E (WO-008b). Needs: a dev schema + running API on 127.0.0.1:8000 (see frontend/README.md)
// and E2E_USER_ID / E2E_PASSWORD (names only; values come from the shell, never from files).
// Vite proxies /api to the backend (vite.config.ts); VITE_API_MOCK is deliberately NOT set.
const PORT = 5175

export default defineConfig({
  testDir: '../tests/frontend/e2e-real',
  outputDir: '../test-results-real',
  forbidOnly: true,
  workers: 1,
  reporter: [['list'], ['junit', { outputFile: '../reports/junit-fe-e2e-real.xml' }]],
  use: { baseURL: `http://127.0.0.1:${PORT}`, locale: 'ko-KR' },
  webServer: {
    command: `npx vite --port ${PORT} --strictPort --host 127.0.0.1`,
    url: `http://127.0.0.1:${PORT}/login`,
    reuseExistingServer: false,
    timeout: 60_000,
  },
  projects: [{ name: 'desktop-chromium', use: { ...devices['Desktop Chrome'], viewport: { width: 1280, height: 800 } } }],
})
