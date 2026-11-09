import { expect, test } from '@playwright/test'

test('missing Gemini configuration has an explicit unavailable view and monitoring still renders', async ({ page }) => {
  const errors: string[] = []
  page.on('pageerror', error => errors.push(error.message))
  await page.goto('/')
  await page.getByRole('button', { name: 'AI Investigation', exact: true }).click()
  await expect(page.getByRole('heading', { name: 'AI Investigation', exact: true })).toBeVisible()
  await expect(page.getByRole('alert')).toContainText('GEMINI_API_KEY')
  await expect(page.getByRole('button', { name: 'Start Investigation' })).toBeDisabled()
  await page.getByRole('button', { name: 'Application Monitoring', exact: true }).click()
  await expect(page.getByRole('heading', { name: 'Live monitoring' })).toBeVisible()
  await expect.poll(() => page.getByLabel('Running process').locator('option').count()).toBeGreaterThan(1)
  expect(errors).toEqual([])
})
