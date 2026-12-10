import { expect, test } from '@playwright/test'

test('mobile navigation traps focus, supports Escape and reaches all eight pages', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 })
  await page.goto('/')
  const trigger = page.getByRole('button', { name: 'Open navigation' })
  await trigger.click()
  await expect(page.getByRole('dialog', { name: 'Workspace navigation' })).toBeVisible()
  expect(await page.locator('[id]').evaluateAll(nodes => new Set(nodes.map(node => node.id)).size === nodes.length)).toBe(true)
  await page.keyboard.press('Escape')
  await expect(trigger).toBeFocused()
  for (const label of ['Application Monitoring', 'System & Network Monitoring', 'Analytics', 'Anomalies', 'AI Investigation', 'Reports', 'Settings', 'Home']) {
    await trigger.click()
    const dialog = page.getByRole('dialog', { name: 'Workspace navigation' })
    await dialog.getByRole('button', { name: label, exact: true }).click()
    await expect(dialog).not.toBeVisible()
    await expect(page.getByRole('main')).toBeFocused()
    await expect(page.getByRole('heading', { level: 1 })).toBeVisible()
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true)
  }
  await trigger.click()
  await page.getByRole('dialog', { name: 'Workspace navigation' }).getByRole('link', { name: 'Session history' }).click()
  await expect(page.getByRole('dialog', { name: 'Workspace navigation' })).not.toBeVisible()
  await expect(page).toHaveURL(/#home-activity$/)
  await expect(page.getByRole('region', { name: 'Recent activity' })).toBeVisible()
})

test('pausing and keyboard inspection leave a real process capture recording', async ({ page, request }) => {
  let id: string | undefined
  try {
    const processes = await (await request.get('/api/processes')).json()
    const target = processes.find((row: { pid: number }) => row.pid === process.pid)
    await page.goto('/')
    await page.getByRole('button', { name: 'Application Monitoring', exact: true }).click()
    await page.getByLabel('Running process').selectOption(`${target.pid}:${target.create_time}`)
    await page.getByLabel('Interval (seconds)').fill('0.2')
    await page.getByRole('button', { name: 'Start monitoring', exact: true }).click()
    await expect(page.getByRole('img', { name: /CPU utilization:/ })).toBeVisible()
    id = (await (await request.get('/api/sessions')).json()).items.find((row: { pid: number; state: string }) => row.pid === process.pid && row.state === 'running').id
    await expect.poll(async () => Number(await page.getByRole('slider').getAttribute('max'))).toBeGreaterThan(2)
    await page.getByRole('button', { name: 'Pause view' }).click()
    const slider = page.getByRole('slider')
    const max = await slider.getAttribute('max')
    const before = (await (await request.get(`/api/sessions/${id}/metrics`)).json()).items.length
    const plot = page.locator('.monitor-grid > .chart-panel .recharts-surface')
    await plot.hover({ position: { x: 150, y: 100 } })
    await plot.click({ position: { x: 150, y: 100 } })
    await expect(page.getByText('Selected sample', { exact: true })).toBeVisible()
    await slider.focus()
    await page.keyboard.press('Home')
    await expect(slider).toHaveValue('0')
    await expect(page.getByText('Selected sample', { exact: true })).toBeVisible()
    await expect.poll(async () => (await (await request.get(`/api/sessions/${id}/metrics`)).json()).items.length).toBeGreaterThan(before)
    await expect(slider).toHaveAttribute('max', max!)
    await page.getByRole('button', { name: 'Resume view' }).click()
    await expect.poll(async () => Number(await slider.getAttribute('max'))).toBeGreaterThan(Number(max))
    await page.getByRole('group', { name: 'Primary monitoring signal' }).getByRole('button', { name: 'Memory', exact: true }).click()
    await expect(page.locator('.monitor-grid > .chart-panel')).toHaveAttribute('aria-label', 'Resident memory chart')
    await expect(page.getByRole('status')).toHaveText('running')
    await page.setViewportSize({ width: 320, height: 844 })
    await expect.poll(() => page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true)
    await page.getByRole('button', { name: 'Stop', exact: true }).click()
    await expect(page.getByRole('status')).toHaveText('stopped')
  } finally {
    if (id) await request.post(`/api/sessions/${id}/stop`)
  }
})
