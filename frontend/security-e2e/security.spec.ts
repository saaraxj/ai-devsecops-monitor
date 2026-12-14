import { expect, test } from '@playwright/test'
import { readFile, writeFile } from 'node:fs/promises'
import path from 'node:path'

async function navigate(page: import('@playwright/test').Page, name: string) {
  const menu = page.getByRole('button', { name: 'Open navigation' })
  if (await menu.isVisible()) await menu.click()
  await page.getByRole('button', { name, exact: true }).click()
}

test('real authorized security finding, manual correction, re-scan, themes and history', async ({ page, request }) => {
  const baseline = (await (await request.get('/api/security/audits')).json()).total as number
  const errors: string[] = []
  page.on('pageerror', error => errors.push(error.message))
  await page.goto('/')
  await navigate(page, 'DevSecOps')
  await expect(page.getByRole('heading', { name: 'DevSecOps', exact: true })).toBeVisible()
  await page.getByLabel('Authorized project', { exact: true }).selectOption('controlled')
  await expect(page.getByRole('button', { name: 'Run Audit' })).toBeDisabled()
  await page.getByRole('checkbox', { name: /I authorize a read-only audit/ }).check()
  await page.getByRole('button', { name: 'Run Audit' }).click()
  await expect(page.getByRole('status')).toHaveText('failed', { timeout: 20000 })
  await expect(page.getByRole('cell', { name: 'B602', exact: true })).toBeVisible()
  await expect(page.getByRole('region', { name: 'Security findings' })).toContainText('Unavailable')
  for (const theme of ['dark', 'light']) {
    await page.setViewportSize({ width: 1440, height: 1000 })
    await navigate(page, 'Settings')
    await page.getByRole('button', { name: theme === 'dark' ? 'Dark' : 'Light', exact: true }).click()
    await navigate(page, 'DevSecOps')
    await page.getByRole('button', { name: /View security audit/ }).first().click()
    for (const width of [1440, 768, 390, 320]) {
      await page.setViewportSize({ width, height: 900 })
      await expect.poll(() => page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true)
      if (width === 1440 || width === 390) await page.screenshot({ path: `test-results/m9-security-${theme}-${width}.png`, fullPage: true })
    }
  }
  // Test harness simulates a human editor. The application exposes no fix/write endpoint.
  const manifest = JSON.parse(await readFile(process.env.M9_TEST_TARGET_MANIFEST ?? path.resolve('../backend/data/m9-test-target.json'), 'utf8'))
  await writeFile(path.join(manifest.project, 'unsafe.py'), 'answer = 42\n')
  await page.getByRole('checkbox', { name: /I authorize a read-only audit/ }).check()
  await page.getByRole('button', { name: 'Re-scan', exact: true }).click()
  await expect(page.getByRole('status')).toHaveText('incomplete', { timeout: 20000 })
  await expect(page.getByRole('region', { name: 'Security re-scan comparison' })).toContainText('Not observed in comparable completed scanner results')
  await expect(page.getByRole('cell', { name: 'B602', exact: true })).toHaveCount(0)
  await expect(page.getByRole('region', { name: 'Security audit history' }).getByRole('button', { name: /View security audit/ })).toHaveCount(Math.min(25, baseline + 2))
  await page.reload()
  await navigate(page, 'DevSecOps')
  await expect(page.getByRole('region', { name: 'Security audit history' }).getByRole('button', { name: /View security audit/ })).toHaveCount(Math.min(25, baseline + 2))
  expect(errors).toEqual([])
})

test('unauthorized aliases, extra command parameters and false consent are rejected', async ({ request }) => {
  for (const project of ['../outside', 'controlled;touch injected']) {
    expect((await request.post('/api/security/audits', { data: { project, authorized: true } })).status()).toBe(422)
  }
  expect((await request.post('/api/security/audits', { data: { project: 'not-authorized', authorized: true } })).status()).toBe(403)
  expect((await request.post('/api/security/audits', { data: { project: 'controlled', authorized: false } })).status()).toBe(422)
  expect((await request.post('/api/security/audits', { data: { project: 'controlled', authorized: true, command: 'shell' } })).status()).toBe(422)
})
