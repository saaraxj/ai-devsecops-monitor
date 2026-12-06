import { defineConfig } from '@playwright/test'

const python = process.platform === 'win32' ? '.\\.venv\\Scripts\\python.exe' : './.venv/bin/python'

export default defineConfig({
  testDir: './agent-e2e', timeout: 30000, workers: 1,
  use: {
    baseURL: 'http://127.0.0.1:5173', browserName: 'chromium',
    launchOptions: process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH ? { executablePath: process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH } : {},
  },
  webServer: [
    {
      command: `${python} -m uvicorn agent_browser_app:app --app-dir tests --host 127.0.0.1 --port 8000`,
      cwd: '../backend', env: { REPORTS_USE_AI: 'false', DATABASE_URL: 'sqlite:///./data/agent-browser.db' },
      url: 'http://127.0.0.1:8000/api/health', reuseExistingServer: false,
    },
    { command: 'npm run dev', url: 'http://127.0.0.1:5173', reuseExistingServer: false },
  ],
})
