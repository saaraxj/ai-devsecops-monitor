import { expect, test } from '@playwright/test'

const pages = [
  ['Home', 'Your PC, at a glance'],
  ['Application Monitoring', 'Live monitoring'],
  ['System & Network Monitoring', 'System & Network Monitoring'],
  ['Analytics', 'Performance Analytics'], ['Anomalies', 'Anomalies'],
  ['AI Investigation', 'AI Investigation'], ['Reports', 'Reports'], ['Settings', 'Settings'],
] as const

test('theme, collapsed navigation and reload preserve both real active captures', async ({ page, request }) => {
  // Includes two live captures, screenshots, reload/replay and both Stop workflows.
  test.setTimeout(60000)
  const errors: string[] = []
  page.on('pageerror', error => errors.push(error.message))
  let processId: string | undefined
  let systemId: string | undefined
  try {
    const processes = await (await request.get('/api/processes')).json()
    const target = processes.find((row: { pid: number }) => row.pid === process.pid)
    await page.goto('/')
    await page.getByRole('button', { name: 'Application Monitoring', exact: true }).click()
    await page.getByLabel('Running process').selectOption(`${target.pid}:${target.create_time}`)
    await page.getByLabel('Interval (seconds)').fill('0.2')
    await page.getByRole('button', { name: 'Start monitoring', exact: true }).click()
    await expect(page.getByRole('img', { name: /Resident memory:/ })).toBeVisible()
    processId = (await (await request.get('/api/sessions')).json()).items.find((row: { pid: number; state: string }) => row.pid === process.pid && row.state === 'running').id
    await page.getByRole('button', { name: 'System & Network Monitoring', exact: true }).click()
    await page.getByLabel('System sampling (seconds)').fill('0.2')
    await page.getByRole('button', { name: 'Start system monitoring' }).click()
    await expect(page.getByRole('meter', { name: 'System CPU performance gauge' })).toHaveAttribute('aria-valuenow', /\d/)
    systemId = (await (await request.get('/api/system/sessions')).json()).items.find((row: { state: string }) => row.state === 'running').id
    const before = (await (await request.get(`/api/sessions/${processId}/metrics`)).json()).items.length
    await page.getByRole('button', { name: 'Settings', exact: true }).click()
    await expect(page.getByRole('main')).toBeFocused()
    await page.getByRole('button', { name: 'Dark', exact: true }).click()
    await expect(page.locator('html')).toHaveAttribute('data-theme', 'dark')
    await page.getByRole('checkbox', { name: 'Interface animations' }).uncheck()
    await page.getByRole('button', { name: 'Collapse sidebar' }).click()
    await page.getByRole('button', { name: 'Application Monitoring', exact: true }).click()
    await expect(page.getByRole('status')).toHaveText('running')
    await page.getByRole('combobox', { name: 'CPU utilization visible samples' }).selectOption('60')
    await page.getByRole('button', { name: 'About CPU utilization' }).click()
    await expect(page.getByRole('tooltip', { name: /multi-core work/ })).toBeVisible()
    await page.keyboard.press('Escape')
    await expect(page.getByRole('tooltip', { name: /multi-core work/ })).toBeHidden()
    await page.screenshot({ path: 'test-results/m7-application-dark.png', fullPage: true })
    await expect.poll(async () => (await (await request.get(`/api/sessions/${processId}/metrics`)).json()).items.length).toBeGreaterThan(before)
    await page.getByRole('button', { name: 'Switch to light theme' }).click()
    await expect(page.getByRole('status')).toHaveText('running')
    await page.screenshot({ path: 'test-results/m7-application-light.png', fullPage: true })
    await page.getByRole('button', { name: 'System & Network Monitoring', exact: true }).click()
    await expect(page.getByRole('status')).toHaveText('running')
    await page.getByText('Explore raw counters and session deltas', { exact: true }).click()
    await expect(page.getByRole('columnheader', { name: 'Raw cumulative' })).toBeVisible()
    await page.screenshot({ path: 'test-results/m7-system-light.png', fullPage: true })
    await page.reload()
    await expect(page.locator('html')).toHaveAttribute('data-theme', 'light')
    await expect(page.locator('html')).toHaveAttribute('data-motion', 'reduced')
    await expect(page.getByRole('button', { name: 'Expand sidebar' })).toBeVisible()
    await page.getByRole('button', { name: 'Application Monitoring', exact: true }).click()
    await page.getByRole('button', { name: `View ${target.name} session ${processId}` }).click()
    await expect(page.getByRole('status')).toHaveText('running')
    await page.getByRole('button', { name: 'Stop', exact: true }).click()
    await expect(page.getByRole('status')).toHaveText('stopped')
    await page.getByRole('button', { name: 'System & Network Monitoring', exact: true }).click()
    await page.getByRole('button', { name: `View system session ${systemId}` }).click()
    await expect(page.getByRole('status')).toHaveText('running')
    await page.getByRole('button', { name: 'Stop system monitoring' }).click()
    await expect(page.getByRole('status')).toHaveText('stopped')
    expect(errors).toEqual([])
  } finally {
    if (processId) await request.post(`/api/sessions/${processId}/stop`)
    if (systemId) await request.post(`/api/system/sessions/${systemId}/stop`)
  }
})

test('all eight pages render in both themes at desktop, tablet and narrow mobile widths', async ({ page }) => {
  test.setTimeout(60000)
  const errors: string[] = []
  page.on('pageerror', error => errors.push(error.message))
  await page.emulateMedia({ reducedMotion: 'reduce' })
  await page.goto('/')
  for (const theme of ['dark', 'light']) {
    await page.getByRole('button', { name: 'Settings', exact: true }).click()
    await page.getByRole('button', { name: theme === 'dark' ? 'Dark' : 'Light', exact: true }).click()
    for (const [navigation, heading] of pages) {
      await page.getByRole('button', { name: navigation, exact: true }).click()
      await expect(page.getByRole('heading', { name: heading, exact: true })).toBeVisible()
      await expect(page.getByRole('button', { name: navigation, exact: true })).toHaveAttribute('aria-current', 'page')
      expect(await page.getByRole('main').count()).toBe(1)
      if (navigation === 'Analytics' || navigation === 'Anomalies') await expect(page.getByRole('status')).toContainText('complete')
      if (navigation === 'Reports') await expect(page.getByRole('article', { name: 'Report preview' })).toBeVisible({ timeout: 15000 })
      for (const width of [1440, 768, 390, 320]) {
        await page.setViewportSize({ width, height: 900 })
        await expect.poll(() => page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true)
        // Wait for Recharts' asynchronous ResizeObserver before reviewing a capture.
        await expect.poll(() => page.locator('.recharts-responsive-container:visible').evaluateAll(elements => elements.every(element => {
          const surface = element.querySelector('.recharts-wrapper > svg.recharts-surface')
          return surface && Math.abs(surface.getBoundingClientRect().width - element.getBoundingClientRect().width) < 2
        }))).toBe(true)
        if (width === 1440 || width === 390) await page.screenshot({ path: `test-results/m7-${navigation.split(' ')[0].toLowerCase()}-${theme}-${width}.png`, fullPage: navigation !== 'Reports' })
      }
    }
  }
  expect(errors).toEqual([])
})

test('keyboard navigation reaches content and theme follows system changes until overridden', async ({ page }) => {
  await page.emulateMedia({ colorScheme: 'dark', reducedMotion: 'reduce' })
  await page.goto('/')
  await expect(page.locator('html')).toHaveAttribute('data-theme', 'dark')
  await page.keyboard.press('Tab')
  await expect(page.getByRole('link', { name: 'Skip to content' })).toBeFocused()
  await page.keyboard.press('Enter')
  await expect(page.getByRole('main')).toBeFocused()
  await page.emulateMedia({ colorScheme: 'light' })
  await expect(page.locator('html')).toHaveAttribute('data-theme', 'light')
  await page.getByRole('button', { name: 'Switch to dark theme' }).click()
  await page.emulateMedia({ colorScheme: 'dark' })
  await page.emulateMedia({ colorScheme: 'light' })
  await expect(page.locator('html')).toHaveAttribute('data-theme', 'dark')
  await page.reload()
  await expect(page.locator('html')).toHaveAttribute('data-theme', 'dark')
  await page.setViewportSize({ width: 1440, height: 900 })
  await page.emulateMedia({ reducedMotion: 'no-preference' })
  await page.getByRole('button', { name: 'Analytics', exact: true }).click()
  const indicator = page.getByRole('button', { name: 'Analytics', exact: true }).locator('.nav-indicator')
  await expect(indicator).toHaveCSS('animation-name', 'nav-indicator-in')
  await page.emulateMedia({ reducedMotion: 'reduce' })
  await expect(indicator).toHaveCSS('animation-name', 'none')
})
