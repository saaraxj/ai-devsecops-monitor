import { expect, test } from '@playwright/test'

test('Home lands with real transient metrics, personalization and no automatic persistent work', async ({ page, request }) => {
  test.setTimeout(60000)
  const posts: string[] = []
  const errors: string[] = []
  page.on('request', req => { if (req.method() === 'POST') posts.push(req.url()) })
  page.on('pageerror', error => errors.push(error.message))
  const sessionsBefore = (await (await request.get('/api/sessions')).json()).total
  const systemsBefore = (await (await request.get('/api/system/sessions')).json()).total
  await page.goto('/')
  await expect(page.getByRole('heading', { name: 'Your PC, at a glance' })).toBeVisible()
  await expect(page.getByRole('button', { name: 'Home', exact: true })).toHaveAttribute('aria-current', 'page')
  await expect(page.getByRole('meter', { name: 'Home CPU usage' })).toHaveAttribute('aria-valuenow', /\d/, { timeout: 15000 })
  await expect(page.getByRole('meter', { name: 'Home RAM usage' })).toHaveAttribute('aria-valuenow', /\d/)
  await expect(page.getByRole('region', { name: 'Home storage', exact: true })).toContainText('GiB')
  await expect(page.getByRole('status')).toContainText('Live snapshot')
  const snapshot = await (await request.get('/api/home/snapshot')).json()
  expect(snapshot.ram_total_bytes).toBeGreaterThan(0)
  expect(snapshot.cpu_percent).toBeGreaterThanOrEqual(0)
  expect(snapshot.cpu_percent).toBeLessThanOrEqual(100)
  await expect(page.getByRole('button', { name: 'Personalize', exact: true })).toHaveCount(0)
  await page.getByRole('button', { name: 'Settings', exact: true }).click()
  const personalization = page.getByRole('region', { name: 'Dashboard Personalization' })
  await expect(personalization).toBeVisible()
  await personalization.getByRole('button', { name: 'Personalize', exact: true }).click()
  await page.getByLabel('What should we call you? (optional)').fill('Ari')
  await page.getByRole('button', { name: 'Save name' }).click()
  await expect(personalization.getByRole('status')).toHaveText('Name saved on this device.')
  await page.getByRole('button', { name: 'Home', exact: true }).click()
  await expect(page.getByText(/Good (morning|afternoon|evening), Ari/)).toBeVisible()
  await page.reload()
  await expect(page.getByText(/Good (morning|afternoon|evening), Ari/)).toBeVisible()
  await page.getByText('How this score is calculated', { exact: true }).click()
  await expect(page.getByRole('columnheader', { name: 'Points lost' })).toBeVisible()
  for (const theme of ['dark', 'light']) {
    await page.getByRole('button', { name: 'Settings', exact: true }).click()
    await page.getByRole('button', { name: theme === 'dark' ? 'Dark' : 'Light', exact: true }).click()
    await expect(personalization).toContainText('Greeting name: Ari')
    await personalization.getByRole('button', { name: 'Personalize', exact: true }).click()
    await expect(page.getByLabel('What should we call you? (optional)')).toHaveValue('Ari')
    await page.getByLabel('What should we call you? (optional)').fill('Unsaved edit')
    for (const width of [1440, 390, 320]) {
      await page.setViewportSize({ width, height: 900 })
      await expect.poll(() => page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true)
      if (width !== 320) await page.screenshot({ path: `test-results/personalization-${theme}-${width}.png`, fullPage: true })
    }
    await page.getByRole('button', { name: 'Cancel', exact: true }).click()
    await page.getByRole('button', { name: 'Home', exact: true }).click()
    await expect(page.getByText(/Good (morning|afternoon|evening), Ari/)).toBeVisible()
    await expect(page.getByRole('button', { name: 'Personalize', exact: true })).toHaveCount(0)
    await expect(page.getByRole('region', { name: 'Home CPU', exact: true }).locator('.recharts-surface')).toBeVisible({ timeout: 12000 })
    for (const width of [1440, 768, 390, 320]) {
      await page.setViewportSize({ width, height: 900 })
      await expect.poll(() => page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true)
      if (width === 1440 || width === 390) await page.screenshot({ path: `test-results/home-${theme}-${width}.png`, fullPage: true })
    }
  }
  expect((await (await request.get('/api/sessions')).json()).total).toBe(sessionsBefore)
  expect((await (await request.get('/api/system/sessions')).json()).total).toBe(systemsBefore)
  expect(posts).toEqual([])
  expect(errors).toEqual([])
})

test('quick actions and recent details preserve real concurrent captures, findings and report versions', async ({ page, request }) => {
  test.setTimeout(90000)
  let processId: string | undefined
  let systemId: string | undefined
  const errors: string[] = []
  page.on('pageerror', error => errors.push(error.message))
  try {
    await page.goto('/')
    await page.getByRole('button', { name: 'Monitor an application', exact: false }).click()
    const target = (await (await request.get('/api/processes')).json()).find((row: { pid: number }) => row.pid === process.pid)
    await page.getByLabel('Running process').selectOption(`${target.pid}:${target.create_time}`)
    await page.getByLabel('Interval (seconds)').fill('0.2')
    await page.getByRole('button', { name: 'Start monitoring', exact: true }).click()
    await expect(page.getByRole('img', { name: /Resident memory:/ })).toBeVisible()
    processId = (await (await request.get('/api/sessions')).json()).items.find((row: { pid: number; state: string }) => row.pid === process.pid && row.state === 'running').id
    // Bounded real CPU work in the owned monitored runner; no inserted metric rows.
    const until = performance.now() + 1000
    while (performance.now() < until) Math.sqrt(performance.now())
    await page.getByRole('button', { name: 'Home', exact: true }).click()
    await page.getByRole('button', { name: 'Monitor system and network', exact: false }).click()
    await page.getByLabel('System sampling (seconds)').fill('0.2')
    await page.getByRole('button', { name: 'Start system monitoring' }).click()
    await expect(page.getByRole('img', { name: /System RAM:/ })).toBeVisible()
    systemId = (await (await request.get('/api/system/sessions')).json()).items.find((row: { state: string }) => row.state === 'running').id
    const before = (await (await request.get(`/api/sessions/${processId}/metrics`)).json()).items.length
    await page.getByRole('button', { name: 'Home', exact: true }).click()
    await expect(page.getByRole('button', { name: `Open active process session ${processId}` })).toBeVisible()
    await expect(page.getByRole('button', { name: `Open active system session ${systemId}` })).toBeVisible()
    await page.getByRole('button', { name: /Switch to .* theme/ }).click()
    await expect.poll(async () => (await (await request.get(`/api/sessions/${processId}/metrics`)).json()).items.length).toBeGreaterThan(before)
    await page.getByRole('button', { name: `Open active process session ${processId}` }).click()
    await expect(page.getByRole('status')).toHaveText('running')
    await page.getByRole('button', { name: 'Stop', exact: true }).click()
    await expect(page.getByRole('status')).toHaveText('stopped')
    // Explicit, capture-local demonstration thresholds for the measured CPU interval.
    await request.post(`/api/sessions/${processId}/analyze`, { data: { cpu_high_percent: 0.1, cpu_sustained_seconds: 0.2 } })
    await expect.poll(async () => (await (await request.get(`/api/sessions/${processId}/analytics`)).json()).status).toBe('complete')
    const findings = (await (await request.get(`/api/sessions/${processId}/anomalies`)).json()).items
    expect(findings.length).toBeGreaterThan(0)
    await page.getByRole('button', { name: 'Home', exact: true }).click()
    await page.getByRole('group', { name: 'Activity filter' }).getByRole('button', { name: 'Show recent findings' }).click()
    const latestFinding = [...findings].sort((a, b) => Date.parse(b.timestamp) - Date.parse(a.timestamp))[0]
    const finding = page.getByRole('button', { name: `Review historical anomaly ${latestFinding.id}` })
    await expect(finding).toBeVisible()
    await finding.click()
    await expect(page.getByRole('heading', { name: 'Anomalies', exact: true })).toBeVisible()
    await expect(page.getByLabel('Historical session', { exact: true })).toHaveValue(processId!)
    await expect.poll(async () => (await (await request.get(`/api/reports?mode=process&session_id=${processId}`)).json()).items[0]?.status).toBe('completed')
    const saved = (await (await request.get(`/api/reports?mode=process&session_id=${processId}`)).json()).items[0]
    await page.getByRole('button', { name: 'Home', exact: true }).click()
    await page.getByRole('group', { name: 'Activity filter' }).getByRole('button', { name: 'Show recent reports' }).click()
    await page.getByRole('button', { name: `Open report ${saved.id}` }).click()
    await expect(page.getByLabel('Report session')).toHaveValue(processId!)
    await expect(page.getByRole('status')).toContainText(`Version ${saved.version}`)
    await expect(page.getByRole('article', { name: 'Report preview' })).toBeVisible()
    await page.getByRole('button', { name: 'Home', exact: true }).click()
    await page.getByRole('button', { name: `Open active system session ${systemId}` }).click()
    await expect(page.getByRole('status')).toHaveText('running')
    await page.getByRole('button', { name: 'Stop system monitoring' }).click()
    await page.getByRole('button', { name: 'Home', exact: true }).click()
    await page.getByRole('button', { name: 'Investigate an issue', exact: false }).click()
    await expect(page.getByRole('heading', { name: 'AI Investigation', exact: true })).toBeVisible()
    expect(errors).toEqual([])
  } finally {
    if (processId) await request.post(`/api/sessions/${processId}/stop`)
    if (systemId) await request.post(`/api/system/sessions/${systemId}/stop`)
  }
})

test('Home discloses lost connection and recovers without presenting a stale healthy score', async ({ page }) => {
  await page.goto('/')
  await expect(page.getByRole('status')).toContainText('Live snapshot')
  await page.route('**/api/home/snapshot', route => route.abort('connectionrefused'))
  await page.getByRole('button', { name: 'Refresh Home', exact: true }).click()
  await expect(page.getByRole('alert')).toContainText('Cannot reach the backend')
  await expect(page.getByRole('meter', { name: 'PC performance score' })).not.toHaveAttribute('aria-valuenow')
  await expect(page.getByText('Current insights need fresh', { exact: false })).toBeVisible()
  await page.unroute('**/api/home/snapshot')
  await page.getByRole('button', { name: 'Refresh Home', exact: true }).click()
  await expect(page.getByRole('status')).toContainText('Live snapshot')
})
