import { expect, test } from '@playwright/test'

for (const mode of ['process', 'system'] as const) {
  test(`${mode} investigation uses real evidence and ${mode === 'process' ? 'approves' : 'rejects'} follow-up`, async ({ page, request }) => {
    const errors: string[] = []
    page.on('pageerror', error => errors.push(error.message))
    const prefix = mode === 'process' ? '/api/sessions' : '/api/system/sessions'
    let parameters: Record<string, number> = { sample_interval_seconds: 0.2 }
    if (mode === 'process') {
      const processes = await (await request.get('/api/processes')).json()
      const target = processes.find((row: { pid: number }) => row.pid === process.pid)
      expect(target).toBeTruthy()
      parameters = { ...parameters, pid: target.pid, process_create_time: target.create_time }
    }
    const response = await request.post(prefix, { data: parameters })
    expect(response.ok()).toBeTruthy()
    const capture = await response.json()
    await expect.poll(async () => (await (await request.get(`${prefix}/${capture.id}/metrics`)).json()).items.length).toBeGreaterThanOrEqual(2)
    await request.post(`${prefix}/${capture.id}/stop`)
    await expect.poll(async () => (await (await request.get(`${prefix}/${capture.id}/analytics`)).json()).status).toBe('complete')
    await page.goto('/')
    await page.getByRole('button', { name: 'AI Investigation', exact: true }).click()
    await page.getByLabel('Investigation monitoring mode').selectOption(mode)
    await page.getByLabel('Investigation session', { exact: true }).selectOption(capture.id)
    await page.getByLabel('Optional workload context').fill('Browser regression workload, user-reported')
    await page.getByRole('button', { name: 'Start Investigation' }).click()
    await expect(page.getByRole('status')).toHaveText('awaiting_approval')
    await expect(page.getByText('Stored measurements retrieved by the real tool.')).toBeVisible()
    await expect(page.getByLabel('Tool execution evidence')).toContainText('get session metrics')
    await page.getByRole('link', { name: /Evidence/ }).first().click()
    await expect(page.getByLabel('Tool execution evidence').getByRole('heading', { name: /get session metrics/ })).toBeVisible()
    await expect(page.getByRole('meter', { name: 'Data Quality Score', exact: true })).toBeVisible()
    await expect(page.getByRole('meter', { name: 'Behavioural Interpretation Confidence', exact: true })).toBeVisible()
    await expect(page.getByRole('meter', { name: 'Root Cause Evidence Score', exact: true })).toBeVisible()
    await expect(page.getByRole('region', { name: 'What the evidence can tell us' }).getByText('Browser regression workload, user-reported', { exact: true })).toBeVisible()
    await page.getByText('How this score was calculated').first().click()
    await expect(page.getByRole('term').filter({ hasText: 'Sample depth' })).toBeVisible()
    const history = await (await request.get(`/api/investigations?mode=${mode}`)).json()
    const investigation = history.items.find((item: { process_session_id: string; system_session_id: string }) => (item.process_session_id ?? item.system_session_id) === capture.id)
    expect(investigation).toBeTruthy()
    expect(investigation.conclusion.intelligence.workload_context).toBe('Browser regression workload, user-reported')
    const calls = await (await request.get(`/api/investigations/${investigation.id}/tools`)).json()
    expect(calls.items[0].result.sample_count).toBeGreaterThanOrEqual(2)
    expect(calls.items.some((call: { name: string }) => call.name === 'approved_capture_followup')).toBe(false)
    if (mode === 'process') {
      await page.getByRole('button', { name: 'Approve read-only follow-up' }).click()
      await expect(page.getByRole('status')).toHaveText('completed')
      await expect(page.getByLabel('Verification results')).toContainText('rss_bytes')
    } else {
      await page.getByRole('button', { name: 'Reject follow-up' }).click()
      await expect(page.getByRole('status')).toHaveText('rejected')
      const after = await (await request.get(`/api/investigations/${investigation.id}/tools`)).json()
      expect(after.items).toHaveLength(calls.items.length)
    }
    await page.reload()
    await page.getByRole('button', { name: 'AI Investigation', exact: true }).click()
    await page.getByLabel('Investigation monitoring mode').selectOption(mode)
    await page.getByRole('button', { name: `View investigation ${investigation.id}` }).click()
    await expect(page.getByRole('status')).toHaveText(mode === 'process' ? 'completed' : 'rejected')
    await page.screenshot({ path: `test-results/agent-${mode}.png`, fullPage: true })
    await page.setViewportSize({ width: 390, height: 844 })
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true)
    expect(errors).toEqual([])
  })
}
