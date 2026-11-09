import { expect, test } from '@playwright/test'

test('real process baseline training and evaluation analytics work through the UI', async ({ page, request }) => {
  const processes = await (await request.get('/api/processes')).json()
  const target = processes.find((row: { pid: number }) => row.pid === process.pid)
  const start = async () => (await (await request.post('/api/sessions', { data: {
    pid: target.pid, process_create_time: target.create_time, sample_interval_seconds: 0.2,
  } })).json())
  const baseline = await start()
  try {
    await expect.poll(async () => (await (await request.get(`/api/sessions/${baseline.id}/metrics`)).json()).items.length,
      { timeout: 18000, intervals: [250] }).toBeGreaterThanOrEqual(50)
  } finally { await request.post(`/api/sessions/${baseline.id}/stop`) }
  const errors: string[] = []
  page.on('pageerror', error => errors.push(error.message))
  await page.goto('/')
  await page.getByRole('button', { name: 'Analytics', exact: true }).click()
  // Reproduce the CI ordering: auto-selection finishes loading before the same
  // option is explicitly selected. Its existing result must remain visible.
  await expect(page.getByLabel('Historical session')).toHaveValue(baseline.id)
  await expect(page.getByRole('status')).toContainText('complete')
  await page.getByLabel('Historical session').selectOption(baseline.id)
  await expect(page.getByRole('status')).toContainText('complete')
  await expect(page.getByLabel('Session analytics summary')).toBeVisible()
  await page.getByLabel('Predominantly normal baseline sessions (multi-select)').selectOption(baseline.id)
  await page.getByLabel('I selected predominantly normal baseline runs, not evaluation anomalies.').check()
  await page.getByRole('button', { name: 'Train baseline model' }).click()
  await expect(page.getByText('Model: Ready', { exact: false })).toBeVisible({ timeout: 15000 })
  await expect.poll(async () => {
    const status = await (await request.get('/api/analytics/models/process')).json()
    return status.training?.status === 'complete'
      && status.metadata?.baseline_sessions.some((source: { id: string }) => source.id === baseline.id)
  }, { timeout: 15000 }).toBe(true)
  const evaluation = await start()
  await expect.poll(async () => (await (await request.get(`/api/sessions/${evaluation.id}/metrics`)).json()).items.length).toBeGreaterThanOrEqual(2)
  await request.post(`/api/sessions/${evaluation.id}/stop`)
  await page.getByRole('button', { name: 'Refresh analytics' }).click()
  await page.getByLabel('Historical session').selectOption(evaluation.id)
  await expect(page.getByRole('status')).toContainText('complete')
  const report = await (await request.get(`/api/sessions/${evaluation.id}/analytics`)).json()
  expect(report.ml_status.inference).toBe('complete')
  expect(report.ml_status.scored_rows).toBeGreaterThan(0)
  await expect(page.getByRole('img', { name: /Historical cpu_percent/ })).toBeVisible()
  await page.screenshot({ path: 'test-results/analytics-desktop.png', fullPage: true })
  await page.setViewportSize({ width: 390, height: 844 })
  // Recharts applies the new viewport dimensions through ResizeObserver.
  await expect.poll(() => page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true)
  await page.getByRole('button', { name: 'Anomalies', exact: true }).click()
  await expect(page.getByRole('heading', { name: 'Anomalies', exact: true })).toBeVisible()
  expect(errors).toEqual([])
})

test('system analysis uses real stored host samples and handles an empty baseline', async ({ page, request }) => {
  const session = await (await request.post('/api/system/sessions', { data: { sample_interval_seconds: 0.2 } })).json()
  await expect.poll(async () => (await (await request.get(`/api/system/sessions/${session.id}/metrics`)).json()).items.length).toBeGreaterThanOrEqual(2)
  await request.post(`/api/system/sessions/${session.id}/stop`)
  await page.goto('/')
  await page.getByRole('button', { name: 'Analytics', exact: true }).click()
  await page.getByLabel('Analysis monitoring mode').selectOption('system')
  await page.getByLabel('Historical session').selectOption(session.id)
  await expect(page.getByRole('status')).toContainText('complete')
  await expect(page.getByText('upload bytes per second', { exact: false }).first()).toBeVisible()
  await expect(page.getByText('No compatible baseline model', { exact: false }).first()).toBeVisible()
  await page.getByLabel('Historical metric').selectOption('download_bytes_per_second')
  await expect(page.getByRole('img', { name: /Historical download_bytes_per_second/ })).toBeVisible()
})
