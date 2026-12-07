import { expect, test } from '@playwright/test'

test('entry file shows startup guidance before JavaScript runs', async ({ browser }) => {
  const context = await browser.newContext({ javaScriptEnabled: false })
  try {
    const page = await context.newPage()
    await page.goto('http://127.0.0.1:5173/')
    await expect(page.getByRole('heading', { name: 'AppMonitor AI is starting…' })).toBeVisible()
    await expect(page.getByText('Opening index.html by itself', { exact: false })).toBeVisible()
  } finally { await context.close() }
})

test('renders with connection errors and recovers when the backend returns', async ({ page }) => {
  const errors: string[] = []
  page.on('pageerror', error => errors.push(error.message))
  await page.route('**/api/**', route => route.abort('connectionrefused'))
  await page.goto('/')
  await page.getByRole('button', { name: 'Application Monitoring', exact: true }).click()
  await expect(page.getByRole('heading', { name: 'Live monitoring' })).toBeVisible()
  await expect(page.getByRole('alert')).toContainText('Cannot reach the backend')
  await expect(page.getByLabel('CPU utilization chart')).toBeVisible()
  await expect(page.getByRole('button', { name: 'Start monitoring' })).toBeDisabled()
  await expect(page.getByText('No samples collected yet.', { exact: false })).toBeVisible()
  await page.unroute('**/api/**')
  await page.getByRole('button', { name: 'Refresh processes' }).click()
  await expect(page.getByRole('alert')).toHaveCount(0)
  await expect.poll(() => page.getByLabel('Running process').locator('option').count()).toBeGreaterThan(1)
  expect(errors).toEqual([])
})

test('reports an HTML API response without crashing the dashboard', async ({ page }) => {
  const errors: string[] = []
  page.on('pageerror', error => errors.push(error.message))
  await page.route('**/api/**', route => route.fulfill({
    status: 200, contentType: 'text/html', body: '<html><body>Incorrect SPA fallback</body></html>',
  }))
  await page.goto('/')
  await page.getByRole('button', { name: 'Application Monitoring', exact: true }).click()
  await expect(page.getByRole('heading', { name: 'Live monitoring' })).toBeVisible()
  await expect(page.getByRole('alert')).toContainText('unexpected response')
  await expect(page.getByRole('button', { name: 'Start monitoring' })).toBeDisabled()
  expect(errors).toEqual([])
})

test('collects real process metrics through the browser and persists Stop', async ({ page, request }) => {
  // Monitor this live Node test runner: no fabricated process or metric.
  const response = await request.get('/api/processes')
  expect(response.ok()).toBeTruthy()
  const processes = await response.json()
  const target = processes.find((item: { pid: number }) => item.pid === process.pid)
  expect(target).toBeTruthy()
  const errors: string[] = []
  page.on('pageerror', error => errors.push(error.message))
  await page.goto('/')
  await page.getByRole('button', { name: 'Application Monitoring', exact: true }).click()
  await page.getByLabel('Running process').selectOption(`${target.pid}:${target.create_time}`)
  await page.getByLabel('Interval (seconds)').fill('0.2')
  await page.getByRole('button', { name: 'Start monitoring' }).click()
  await expect(page.getByRole('status')).toHaveText('running')
  await expect(page.getByRole('img', { name: /CPU utilization:/ })).toBeVisible()
  await expect(page.getByRole('img', { name: /Resident memory:/ })).toBeVisible()
  await expect(page.getByRole('img', { name: /Threads:/ })).toBeVisible()
  await page.getByRole('button', { name: /^Stop$/ }).click()
  await expect(page.getByRole('status')).toHaveText('stopped')
  const history = await (await request.get('/api/sessions')).json()
  const session = history.items.find((item: { pid: number }) => item.pid === process.pid)
  expect(session.state).toBe('stopped')
  const metrics = await (await request.get(`/api/sessions/${session.id}/metrics`)).json()
  expect(metrics.items.length).toBeGreaterThan(0)
  expect(metrics.items[0].rss_bytes).toBeGreaterThan(0)
  expect(metrics.items[0].threads).toBeGreaterThanOrEqual(1)
  await page.screenshot({ path: 'test-results/dashboard-desktop.png', fullPage: true })
  await page.setViewportSize({ width: 390, height: 844 })
  await expect(page.getByRole('button', { name: 'Start monitoring' })).toBeVisible()
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true)
  await page.screenshot({ path: 'test-results/dashboard-mobile.png', fullPage: true })
  expect(errors).toEqual([])
})
