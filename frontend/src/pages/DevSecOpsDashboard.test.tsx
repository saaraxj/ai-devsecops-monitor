import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, expect, it, vi } from 'vitest'
import DevSecOpsDashboard from './DevSecOpsDashboard'
import { securityApi, type SecurityAudit } from '../services/securityApi'

vi.mock('../services/securityApi', () => ({ securityApi: { status: vi.fn(), history: vi.fn(), get: vi.fn(), start: vi.fn() } }))
const audit: SecurityAudit = {
  id: 'audit-1', project: 'demo', status: 'completed', threshold: 'high', started_at: '2026-12-14T00:00:00Z', completed_at: '2026-12-14T00:00:05Z',
  previous_id: null, use_ai: false, finding_count: 1, error: null,
  gate: { status: 'failed', blocking_count: 1, unknown_severity_count: 0 }, scanners: [{ scanner: 'npm-audit', status: 'completed', errors: [] }],
  coverage: { source_files: 1, manifests: ['package-lock.json'], partial: false },
  findings: [{ id: 'actual-advisory', scanner: 'npm-audit', vulnerability_id: 'GHSA-controlled', description: 'Actual advisory explanation', severity: 'high',
    package: 'example', installed_version: '1.0.0', patched_versions: ['2.0.0'], aliases: [], file: 'package-lock.json', line: null,
    cvss_score: null, cvss_vector: null, cvss_source: null, url: null, manual_recommendation: 'Upgrade manually and re-scan.' }],
  ai: { status: 'disabled' }, comparison: {},
}
beforeEach(() => {
  localStorage.clear(); vi.resetAllMocks()
  vi.mocked(securityApi.status).mockResolvedValue({ projects: ['demo'], scanners: { 'pip-audit': false, 'npm-audit': true, bandit: true, semgrep: false }, threshold: 'high', ai_configured: false, configuration_error: null, limits: { source_files: 512, snapshot_bytes: 8388608, scanner_seconds: 20, audit_scanner_seconds: 150 }, scope: 'Bounded' })
  vi.mocked(securityApi.history).mockResolvedValue({ items: [], total: 0 })
  vi.mocked(securityApi.start).mockResolvedValue(audit)
  vi.mocked(securityApi.get).mockResolvedValue(audit)
})

it('requires an authorized alias and explicit consent before starting read-only work', async () => {
  const user = userEvent.setup()
  render(<DevSecOpsDashboard />)
  const run = screen.getByRole('button', { name: 'Run Audit' })
  expect(run).toBeDisabled()
  await user.selectOptions(await screen.findByLabelText('Authorized project'), 'demo')
  expect(run).toBeDisabled()
  await user.click(screen.getByRole('checkbox', { name: /I authorize a read-only audit/ }))
  await user.click(run)
  expect(securityApi.start).toHaveBeenCalledWith('demo', 'high', false, undefined)
  await waitFor(() => expect(screen.getByRole('status')).toHaveTextContent('failed'))
  const region = screen.getByRole('region', { name: 'Security findings' })
  expect(within(region).getByText('Unavailable', { exact: true })).toBeInTheDocument()
  expect(within(region).getByText('1.0.0')).toBeInTheDocument()
  expect(within(region).getByText('2.0.0')).toBeInTheDocument()
  expect(screen.getByRole('checkbox', { name: /Include Gemini/ })).toBeDisabled()
})

it('keeps absent CVSS distinct from a published zero and re-scans the selected baseline', async () => {
  const user = userEvent.setup()
  vi.mocked(securityApi.history).mockResolvedValue({ items: [audit], total: 1 })
  vi.mocked(securityApi.get).mockResolvedValue({ ...audit, findings: [{ ...audit.findings[0], cvss_score: 0 }] })
  render(<DevSecOpsDashboard />)
  await user.click(await screen.findByRole('button', { name: 'View security audit audit-1' }))
  expect(await screen.findByText('0.0', { exact: true })).toBeInTheDocument()
  await user.click(screen.getByRole('checkbox', { name: /I authorize/ }))
  await user.click(screen.getByRole('button', { name: 'Re-scan' }))
  expect(securityApi.start).toHaveBeenCalledWith('demo', 'high', false, 'audit-1')
})

it('displays scanner failures without treating a zero-finding incomplete audit as clean', async () => {
  const user = userEvent.setup()
  vi.mocked(securityApi.history).mockResolvedValue({ items: [audit], total: 1 })
  vi.mocked(securityApi.get).mockResolvedValue({ ...audit, findings: [], gate: { status: 'incomplete' }, scanners: [{ scanner: 'semgrep', status: 'unavailable', errors: ['Scanner is not installed'] }], ai: { status: 'unavailable', error: 'Review unavailable' } })
  render(<DevSecOpsDashboard />)
  await user.click(await screen.findByRole('button', { name: 'View security audit audit-1' }))
  expect(screen.getByRole('status')).toHaveTextContent('incomplete')
  expect(screen.getByText('Scanner is not installed')).toBeVisible()
  expect(screen.getByText('No findings returned. An incomplete audit is not a clean scan.')).toBeVisible()
  expect(screen.getByRole('region', { name: 'AI security remediation' })).toHaveTextContent('Review unavailable')
})

it('reports connection failures and does not invent project authorization', async () => {
  vi.mocked(securityApi.status).mockRejectedValue(new Error('Security backend unavailable'))
  render(<DevSecOpsDashboard />)
  expect(await screen.findByRole('alert')).toHaveTextContent('Security backend unavailable')
  expect(screen.getByRole('button', { name: 'Run Audit' })).toBeDisabled()
})

it('distinguishes declared production exclusions from incomplete scanner coverage', async () => {
  const user = userEvent.setup()
  vi.mocked(securityApi.history).mockResolvedValue({ items: [audit], total: 1 })
  vi.mocked(securityApi.get).mockResolvedValue({ ...audit, coverage: { ...audit.coverage, scope_exclusions: ['backend/tests', 'frontend/dist'] } })
  render(<DevSecOpsDashboard />)
  await user.click(await screen.findByRole('button', { name: 'View security audit audit-1' }))
  await user.click(screen.getByText('Production scope exclusions'))
  expect(screen.getByText('backend/tests')).toBeVisible()
  expect(screen.getByText(/Select a fixture directory directly/)).toBeVisible()
  expect(screen.getByRole('region', { name: 'Security scanners' })).toHaveTextContent('Within snapshot bounds')
})
