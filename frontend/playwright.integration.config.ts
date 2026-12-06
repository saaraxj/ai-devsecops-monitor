import { defineConfig } from '@playwright/test'

const python = process.platform === 'win32' ? '.\\.venv\\Scripts\\python.exe' : './.venv/bin/python'

export default defineConfig({
  testDir: './integration-e2e', timeout: 90000, workers: 1,
  use: {
    baseURL: 'http://127.0.0.1:5173', browserName: 'chromium', actionTimeout: 15000,
    launchOptions: process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH ? { executablePath: process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH } : {},
  },
  webServer: [
    {
      command: python + ' -m uvicorn integration_browser_app:app --app-dir tests --host 127.0.0.1 --port 8000',
      cwd: '../backend', env: { GEMINI_API_KEY: '', DATABASE_URL: 'sqlite:///./data/integration-e2e.db' },
      url: 'http://127.0.0.1:8000/api/health', reuseExistingServer: false,
    },
    { command: 'npm run dev', url: 'http://127.0.0.1:5173', reuseExistingServer: false },
  ],
})
