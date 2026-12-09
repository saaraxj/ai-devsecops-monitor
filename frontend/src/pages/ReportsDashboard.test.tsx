import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, expect, it, vi } from 'vitest'
import ReportsDashboard from './ReportsDashboard'
import { analyticsApi } from '../services/analyticsApi'
import { reportApi, type ReportInfo, type ReportPreview } from '../services/reportApi'

vi.mock('../services/analyticsApi', () => ({
  analyticsApi: { sessions: vi.fn() }, analyticsError: (cause: Error) => cause.message,
}))
vi.mock('../services/reportApi', async original => ({
  ...await original<typeof import('../services/reportApi')>(),
  reportApi: { history: vi.fn(), get: vi.fn(), generate: vi.fn(), preview: vi.fn(),
    pdf: (id: string) => '/api/reports/' + id + '/pdf', csv: (id: string) => '/api/reports/' + id + '/csv',
    figure: (id: string, name: string) => '/api/reports/' + id + '/figures/' + name },
}))

const report: ReportInfo = { id: 'saved-report', session_id: 'capture', mode: 'process', version: 1,
  status: 'completed', created_at: '2026-01-01T00:00:10Z', completed_at: '2026-01-01T00:00:12Z',
  error: null, investigation_id: null,
  artifacts: ['pdf', 'csv', 'figure'].map(kind => ({ id: kind, kind, name: kind === 'figure' ? 'cpu_percent' : kind, bytes: 50, sha256: 'hash' })),
}
const preview: ReportPreview = { report, snapshot: {
  mode: 'process', generated_at: report.created_at, session: { id: 'capture', process_name: 'python.exe' },
  summary: { sample_count: 3, duration_seconds: 3, metrics: { cpu_percent: {
    unit: '% of one logical CPU', scope: 'process', count: 3, missing: 0, mean: 90, min: 90,
    max: 90, p95: 90, peak_at: report.created_at, time_weighted_mean: 90, covered_seconds: 2,
    net_change: 0, growth_per_second: 0, trend: 'stable',
  } } }, analysis: { status: 'complete', ml_status: { ready: false }, config: {} },
  anomalies: { total: 1, limit: 500, items: [{ id: 'anomaly', timestamp: report.created_at,
    ended_at: report.created_at, kind: 'cpu', metrics: ['cpu_percent'], method: 'Rule-Based',
    severity: 'High', explanation: 'Measured CPU threshold exceeded.', evidence: { threshold: 85 }, ml_score: null }] },
  investigation: { status: 'unavailable', reason: 'Gemini is unconfigured; no AI conclusion invented.' },
  latest_metrics: {}, storage: [], limitations: ['No per-process network attribution.'],
} }

beforeEach(() => {
  vi.resetAllMocks()
  vi.mocked(analyticsApi.sessions).mockResolvedValue({ items: [
    { id: 'capture', process_name: 'python.exe', state: 'stopped', started_at: report.created_at },
  ], total: 1 })
  vi.mocked(reportApi.history).mockResolvedValue({ items: [report], total: 1 })
  vi.mocked(reportApi.get).mockResolvedValue(report)
  vi.mocked(reportApi.preview).mockResolvedValue(preview)
  vi.mocked(reportApi.generate).mockResolvedValue({ ...report, id: 'new', version: 2, status: 'queued' })
})

it('renders stored statistics, graphs, scoped findings, downloads and AI limitations', async () => {
  render(<ReportsDashboard />)
  expect(await screen.findByRole('article', { name: 'Report preview' })).toBeInTheDocument()
  expect(screen.getByText('Measured CPU threshold exceeded.')).toBeInTheDocument()
  expect(screen.getByText('Gemini is unconfigured; no AI conclusion invented.')).toBeInTheDocument()
  expect(screen.getByText('No per-process network attribution.')).toBeInTheDocument()
  expect(screen.getByRole('link', { name: 'Download PDF' })).toHaveAttribute('href', '/api/reports/saved-report/pdf')
  expect(screen.getByRole('link', { name: 'Export metrics CSV' })).toHaveAttribute('href', '/api/reports/saved-report/csv')
  expect(screen.getByRole('img')).toHaveAttribute('src', '/api/reports/saved-report/figures/cpu_percent')
})

it('regenerates from saved evidence without requesting AI or approving anything', async () => {
  const user = userEvent.setup()
  render(<ReportsDashboard />)
  await screen.findByRole('article', { name: 'Report preview' })
  expect(screen.queryByRole('checkbox')).not.toBeInTheDocument()
  await user.click(screen.getByRole('button', { name: 'Regenerate Report' }))
  expect(reportApi.generate).toHaveBeenCalledWith('process', 'capture', true, false)
  await user.selectOptions(screen.getByLabelText('Report monitoring mode'), 'system')
  await waitFor(() => expect(reportApi.history).toHaveBeenCalledWith('system', 'capture', 0))
})

it('shows generation progress and polls until a preview is ready', async () => {
  vi.mocked(reportApi.get).mockResolvedValueOnce({ ...report, status: 'generating', artifacts: [] })
  render(<ReportsDashboard />)
  expect(await screen.findByRole('status')).toHaveTextContent('generating')
  expect(screen.getByRole('button', { name: 'Regenerate Report' })).toBeDisabled()
  expect(await screen.findByRole('article', { name: 'Report preview' }, { timeout: 3000 })).toBeInTheDocument()
})

it('has honest empty, backend error and generation failure states', async () => {
  vi.mocked(analyticsApi.sessions).mockResolvedValueOnce({ items: [], total: 0 })
  const first = render(<ReportsDashboard />)
  expect(await screen.findByText('No completed captures on this page.', { exact: false })).toBeInTheDocument()
  expect(screen.getByRole('button', { name: 'Generate Report' })).toBeDisabled()
  first.unmount()
  vi.mocked(analyticsApi.sessions).mockRejectedValueOnce(new Error('Backend offline'))
  const second = render(<ReportsDashboard />)
  expect(await screen.findByRole('alert')).toHaveTextContent('Backend offline')
  second.unmount()
  vi.mocked(reportApi.history).mockResolvedValue({ items: [], total: 0 })
  vi.mocked(reportApi.generate).mockRejectedValueOnce(new Error('Report queue is full'))
  render(<ReportsDashboard />)
  const button = screen.getByRole('button', { name: 'Generate Report' })
  await waitFor(() => expect(button).toBeEnabled())
  await userEvent.click(button)
  expect(await screen.findByRole('alert')).toHaveTextContent('Report queue is full')
})

it('keeps a selected preview when the same capture is selected again', async () => {
  render(<ReportsDashboard />)
  await screen.findByRole('article', { name: 'Report preview' })
  await userEvent.selectOptions(screen.getByLabelText('Report session'), 'capture')
  expect(screen.getByRole('article', { name: 'Report preview' })).toBeInTheDocument()
})


it('honors a requested historical capture outside the first history page', async () => {
  render(<ReportsDashboard initialSelection={{ mode: 'system', sessionId: 'older-capture' }} />)
  await screen.findByRole('article', { name: 'Report preview' })
  expect(screen.getByLabelText('Report session')).toHaveValue('older-capture')
  expect(reportApi.history).toHaveBeenCalledWith('system', 'older-capture', 0)
})

it.each(['process', 'system'] as const)('keeps %s capture options and preview when its active mode is reselected', async mode => {
  render(<ReportsDashboard initialSelection={{ mode, sessionId: 'capture' }} />)
  await screen.findByRole('article', { name: 'Report preview' })
  await userEvent.selectOptions(screen.getByLabelText('Report monitoring mode'), mode)
  expect(screen.getByLabelText('Report session')).toHaveValue('capture')
  expect(screen.getByRole('option', { name: /python.exe/ })).toBeInTheDocument()
  expect(screen.getByRole('article', { name: 'Report preview' })).toBeInTheDocument()
})

it('opens the exact version requested from Home instead of selecting a newer report', async () => {
  vi.mocked(reportApi.history).mockResolvedValue({ items: [{ ...report, id: 'newer-report', version: 2 }, report], total: 2 })
  render(<ReportsDashboard initialSelection={{ mode: 'process', sessionId: 'capture', reportId: report.id }} />)
  expect(await screen.findByRole('article', { name: 'Report preview' })).toBeVisible()
  expect(reportApi.get).toHaveBeenCalledWith(report.id)
  expect(reportApi.get).not.toHaveBeenCalledWith('newer-report')
  expect(reportApi.generate).not.toHaveBeenCalled()
})

it('opens the existing AI Investigation workflow explicitly instead of adding an automatic AI control', async () => {
  const change = vi.fn()
  render(<ReportsDashboard onModeChange={change} />)
  await screen.findByRole('article', { name: 'Report preview' })
  expect(screen.queryByRole('checkbox')).not.toBeInTheDocument()
  await userEvent.click(screen.getByRole('button', { name: 'Open AI Investigation' }))
  expect(change).toHaveBeenCalledWith('investigation')
  expect(reportApi.generate).not.toHaveBeenCalled()
})
