import { defineConfig } from '@playwright/test'
import { tmpdir } from 'node:os'
import { join, resolve } from 'node:path'
const root = resolve(__dirname, '..'), data = join(tmpdir(), 'zainsim-e2e')
export default defineConfig({
  testDir: '.', timeout: 240_000, workers: 1, retries: 0, reporter: [['list']], outputDir: 'test-results',
  use: { baseURL: 'http://localhost:3100', viewport: { width: 1440, height: 900 }, deviceScaleFactor: 2, actionTimeout: 15_000,
    // Optional: point at a preinstalled Chromium (cloud containers) instead of the Playwright download.
    launchOptions: process.env.PW_CHROMIUM ? { executablePath: process.env.PW_CHROMIUM } : {} },
  webServer: {
    command: `rm -rf "${data}" && mkdir -p "${data}" && "${root}/.venv/bin/python" -m zainsim.manage init && "${root}/.venv/bin/python" -m uvicorn zainsim.main:app --host 127.0.0.1 --port 3100 --no-access-log`,
    cwd: join(root, 'backend'), env: { PYTHONPATH: join(root, 'backend'), ZAINSIM_DATA: data, ZAINSIM_DB: `sqlite:///${data}/e2e.db`, ZAINSIM_SIM_SPEED: "120" },
    url: 'http://127.0.0.1:3100/api/health', reuseExistingServer: false, timeout: 60_000,
  },
})
