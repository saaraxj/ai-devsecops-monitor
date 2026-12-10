import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, expect, it, vi } from 'vitest'
import AnalyticsDashboard from './AnalyticsDashboard'
import { analyticsApi, type Analysis } from '../services/analyticsApi'

vi.mock('../services/analyticsApi', () => ({ analyticsApi: {
  sessions: vi.fn(), report: vi.fn(), anomalies: vi.fn(), model: vi.fn(), analyze: vi.fn(), train: vi.fn(),
}, analyticsError: (cause: Error) => cause.message }))
vi.mock('../components/HistoryChart', () => ({ HistoryChart: () => <div>Historical graph with anomaly markers</div> }))

const session = { id: 'historical', process_name: 'fixture.exe', started_at: '2026-01-01T00:00:00Z', state: 'stopped' }
const report: Analysis = {
  status: 'complete', error: null, generated_at: '2026-01-01T00:00:10Z', config: {},
  summary: { sample_count: 10, duration_seconds: 10, observed_seconds: 9,
    metrics: { cpu_percent: { unit: '%', scope: 'process', count: 10, missing: 0,
      mean: 25, min: 5, max: 95, p95: 90, peak_at: '2026-01-01T00:00:08Z',
      time_weighted_mean: 24, covered_seconds: 9, net_change: 20,
      growth_per_second: 2, trend: 'increasing' } }, series: [], caveats: [] },
  ml_status: { ready: false, reason: 'No baseline model available' },
}

beforeEach(() => {
  vi.resetAllMocks()
  vi.mocked(analyticsApi.sessions).mockResolvedValue({ items: [session], total: 1 })
  vi.mocked(analyticsApi.report).mockResolvedValue(report)
  vi.mocked(analyticsApi.anomalies).mockResolvedValue({ items: [{ id: 'event', timestamp: session.started_at,
    ended_at: '2026-01-01T00:00:09Z', kind: 'sustained_cpu', metrics: ['cpu_percent'], method: 'Rule-Based',
    severity: 'High', explanation: 'CPU remained above its measured threshold.', evidence: { threshold: 85 }, ml_score: null }], total: 1 })
  vi.mocked(analyticsApi.model).mockResolvedValue({ mode: 'process', ready: false, model_id: null,
    metadata: null, training: null, reason: 'Train a normal baseline' })
  vi.mocked(analyticsApi.analyze).mockResolvedValue({})
  vi.mocked(analyticsApi.train).mockResolvedValue({})
})

it('shows stored statistics, anomalies and an honest ML fallback', async () => {
  render(<AnalyticsDashboard view="analytics" />)
  expect(await screen.findByText('CPU remained above its measured threshold.')).toBeInTheDocument()
  expect(screen.getByLabelText('Session analytics summary')).toHaveTextContent('10')
  expect(screen.getByText('Historical graph with anomaly markers')).toBeInTheDocument()
  expect(screen.getByText('No baseline model available', { exact: false })).toBeInTheDocument()
  expect(screen.getByRole('button', { name: 'Train baseline model' })).toBeDisabled()
})

it('keeps loaded analytics when the already selected session is selected again', async () => {
  const user = userEvent.setup()
  render(<AnalyticsDashboard view="analytics" />)
  await screen.findByText('CPU remained above its measured threshold.')
  expect(screen.getByRole('status')).toHaveTextContent('Analysis: complete')
  await user.selectOptions(screen.getByLabelText('Historical session'), session.id)
  expect(screen.getByRole('status')).toHaveTextContent('Analysis: complete')
  expect(screen.getByLabelText('Session analytics summary')).toHaveTextContent('10')
})

it('reruns with rule overrides and requires explicit baseline selection', async () => {
  const user = userEvent.setup()
  render(<AnalyticsDashboard view="analytics" />)
  await screen.findByText('CPU remained above its measured threshold.')
  await user.click(screen.getByText('Rule threshold overrides (JSON)'))
  await user.clear(screen.getByLabelText('Overrides; empty object uses documented defaults'))
  await user.type(screen.getByLabelText('Overrides; empty object uses documented defaults'), '{{"cpu_high_percent":90}')
  await user.click(screen.getByRole('button', { name: 'Analyze / rerun' }))
  expect(analyticsApi.analyze).toHaveBeenCalledWith('process', 'historical', { cpu_high_percent: 90 })
  await user.selectOptions(screen.getByLabelText('Predominantly normal baseline sessions (multi-select)'), 'historical')
  await user.click(screen.getByLabelText('I selected predominantly normal baseline runs, not evaluation anomalies.'))
  await user.click(screen.getByRole('button', { name: 'Train baseline model' }))
  expect(analyticsApi.train).toHaveBeenCalledWith('process', ['historical'])
})

it('supports system anomaly history and a backend error state', async () => {
  const user = userEvent.setup()
  render(<AnalyticsDashboard view="anomalies" />)
  await screen.findByText('CPU remained above its measured threshold.')
  await user.selectOptions(screen.getByLabelText('Analysis monitoring mode'), 'system')
  await waitFor(() => expect(analyticsApi.report).toHaveBeenCalledWith('system', 'historical'))
  expect(screen.queryByText('Historical graph with anomaly markers')).not.toBeInTheDocument()
  vi.mocked(analyticsApi.sessions).mockRejectedValue(new Error('Backend unavailable'))
  await user.click(screen.getByRole('button', { name: 'Refresh analytics' }))
  expect(await screen.findByRole('alert')).toHaveTextContent('Backend unavailable')
})

it('filters only the current anomaly page by severity and text, and can clear the filters', async () => {
  const user = userEvent.setup()
  render(<AnalyticsDashboard view="anomalies" />)
  await screen.findByText('CPU remained above its measured threshold.')
  const high = screen.getByRole('button', { name: /^high /i })
  expect(within(high).getByText('1 of 1 loaded findings')).toBeInTheDocument()
  await user.click(high)
  expect(screen.getByLabelText('Severity', { exact: true })).toHaveValue('high')
  expect(screen.getByText('CPU remained above its measured threshold.')).toBeVisible()
  await user.click(high)
  expect(screen.getByLabelText('Severity', { exact: true })).toHaveValue('all')
  await user.selectOptions(screen.getByLabelText('Severity', { exact: true }), 'low')
  expect(screen.queryByText('CPU remained above its measured threshold.')).not.toBeInTheDocument()
  expect(screen.getByText('No findings match these filters.', { exact: false })).toBeVisible()
  await user.selectOptions(screen.getByLabelText('Severity', { exact: true }), 'all')
  await user.type(screen.getByLabelText('Search this result page'), 'missing')
  expect(screen.queryByText('CPU remained above its measured threshold.')).not.toBeInTheDocument()
  await user.clear(screen.getByLabelText('Search this result page'))
  expect(screen.getByText('CPU remained above its measured threshold.')).toBeVisible()
})
