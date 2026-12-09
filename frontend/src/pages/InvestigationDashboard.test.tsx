import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, expect, it, vi } from 'vitest'
import InvestigationDashboard from './InvestigationDashboard'
import { analyticsApi } from '../services/analyticsApi'
import { investigationApi, type Investigation } from '../services/investigationApi'

vi.mock('../services/analyticsApi', () => ({ analyticsApi: { sessions: vi.fn(), anomalies: vi.fn() }, analyticsError: (error: Error) => error.message }))
vi.mock('../services/investigationApi', () => ({ investigationApi: {
  status: vi.fn(), start: vi.fn(), get: vi.fn(), history: vi.fn(), tools: vi.fn(), decide: vi.fn(),
} }))

const record: Investigation = {
  id: 'investigation-1', mode: 'process', session_id: 'capture', status: 'awaiting_approval',
  created_at: '2026-01-01T00:00:00Z', process_session_id: 'capture', system_session_id: null,
  error: null, model: 'test-only-provider', anomaly_id: null, anomaly_snapshot: {},
  events: [{ id: 1, timestamp: '2026-01-01T00:00:01Z', state: 'collecting_evidence', summary: 'Read actual stored capture' }],
  conclusion: { observations: [{ text: 'Recorded CPU samples', evidence_ids: ['tool:evidence-1'] }],
    hypotheses: [{ text: 'Workload causation remains unverified', confidence: 'low', evidence_ids: ['tool:evidence-1'] }],
    uncertainties: ['No application log authorized'] }, verification: {},
  approval: { id: 'approval-1', status: 'pending', decision: null, expires_at: '2099-01-01T00:00:00Z',
    proposal: { action: 'capture_followup', arguments: { samples: 1, interval_seconds: 0.2 }, reason: 'Compare another sample',
      expected_impact: 'One read-only measurement', risks: 'Small collection overhead' }, result: {} },
}

beforeEach(() => {
  vi.resetAllMocks()
  vi.mocked(analyticsApi.sessions).mockResolvedValue({ items: [{ id: 'capture', state: 'stopped', started_at: record.created_at }], total: 1 })
  vi.mocked(analyticsApi.anomalies).mockResolvedValue({ items: [], total: 0 })
  vi.mocked(investigationApi.status).mockResolvedValue({ configured: true, model: 'gemini-test', reason: null,
    capabilities: { logs: [], projects: [], bandit_available: true, semgrep_available: false, actions: ['capture_followup'] },
    limits: { rounds: 4, tool_calls: 8, seconds: 150 } })
  vi.mocked(investigationApi.history).mockResolvedValue({ items: [record], total: 1 })
  vi.mocked(investigationApi.start).mockResolvedValue(record)
  vi.mocked(investigationApi.get).mockResolvedValue(record)
  vi.mocked(investigationApi.tools).mockResolvedValue({ items: [{ id: 'evidence-1', ordinal: 1, name: 'get_session_metrics',
    status: 'completed', started_at: record.created_at, ended_at: record.created_at, arguments: {}, result: { sample_count: 3 } }], total: 1 })
})

it('renders missing Gemini configuration without disabling monitoring navigation', async () => {
  vi.mocked(investigationApi.status).mockResolvedValue({ ...(await investigationApi.status()), configured: false, reason: 'AI investigation unavailable: GEMINI_API_KEY is not configured.' })
  render(<InvestigationDashboard />)
  expect(await screen.findByRole('alert')).toHaveTextContent('GEMINI_API_KEY')
  expect(screen.getByRole('button', { name: 'Start Investigation' })).toBeDisabled()
  expect(screen.getByRole('button', { name: 'Application Monitoring' })).toBeEnabled()
  expect(screen.getByRole('heading', { name: /Investigation history/ })).toBeVisible()
})

it('shows tool provenance, hypotheses, approval and verified backend results', async () => {
  const user = userEvent.setup()
  render(<InvestigationDashboard />)
  await waitFor(() => expect(screen.getByRole('button', { name: 'Start Investigation' })).toBeEnabled())
  await user.click(screen.getByRole('button', { name: 'Start Investigation' }))
  expect(investigationApi.start).toHaveBeenCalledWith('process', 'capture', null)
  expect(await screen.findByText('Read actual stored capture')).not.toBeVisible()
  await user.click(screen.getByText('Explore the recorded event trail'))
  expect(screen.getByText('Read actual stored capture')).toBeVisible()
  expect(screen.getByText('Workload causation remains unverified')).toBeVisible()
  for (const link of screen.getAllByRole('link', { name: /Evidence/ })) expect(link).toHaveAttribute('href', '#tool-evidence-1')
  await user.click(screen.getByText('1 source records · inspect the audit trail'))
  expect(within(screen.getByLabelText('Tool execution evidence')).getByText(/get session metrics/)).toBeVisible()
  const completed = { ...record, status: 'completed', verification: { samples: [{ cpu_percent: 12 }] },
    approval: { ...record.approval!, status: 'completed', decision: 'approve' } }
  vi.mocked(investigationApi.decide).mockResolvedValue(completed)
  vi.mocked(investigationApi.get).mockResolvedValue(completed)
  await user.click(screen.getByRole('button', { name: 'Approve read-only follow-up' }))
  expect(investigationApi.decide).toHaveBeenCalledWith('approval-1', 'approve')
  expect(await screen.findByRole('status')).toHaveTextContent('completed')
  expect(screen.getByLabelText('Verification results')).toHaveTextContent('cpu_percent')
  expect(screen.queryByRole('button', { name: 'Approve read-only follow-up' })).not.toBeInTheDocument()
})

it('supports system investigations, rejection and an explicit backend error', async () => {
  const user = userEvent.setup()
  render(<InvestigationDashboard />)
  await user.selectOptions(screen.getByLabelText('Investigation monitoring mode'), 'system')
  await waitFor(() => expect(analyticsApi.sessions).toHaveBeenCalledWith('system', 0))
  await waitFor(() => expect(screen.getByRole('button', { name: 'Start Investigation' })).toBeEnabled())
  await user.click(screen.getByRole('button', { name: 'Start Investigation' }))
  await screen.findByRole('button', { name: 'Reject follow-up' })
  vi.mocked(investigationApi.decide).mockRejectedValue(new Error('Backend unavailable'))
  await user.click(screen.getByRole('button', { name: 'Reject follow-up' }))
  expect(investigationApi.start).toHaveBeenCalledWith('system', 'capture', null)
  expect(investigationApi.decide).toHaveBeenCalledWith('approval-1', 'reject')
  expect(await screen.findByRole('alert')).toHaveTextContent('Backend unavailable')
})

it('does not offer approval for an expired persisted proposal', async () => {
  vi.mocked(investigationApi.get).mockResolvedValue({ ...record, approval: { ...record.approval!, expires_at: '2000-01-01T00:00:00Z' } })
  const user = userEvent.setup()
  render(<InvestigationDashboard />)
  await user.click(await screen.findByRole('button', { name: 'View investigation investigation-1' }))
  expect(await screen.findByRole('button', { name: 'Approve read-only follow-up' })).toBeDisabled()
  expect(screen.getByRole('button', { name: 'Reject follow-up' })).toBeDisabled()
})

it('keeps recent progress concise and lets the operator expand the complete event history', async () => {
  const user = userEvent.setup()
  const events = Array.from({ length: 7 }, (_, index) => ({
    id: index + 1, timestamp: record.created_at, state: 'selecting_tools', summary: `Recorded diagnostic step ${index + 1}`,
  }))
  vi.mocked(investigationApi.get).mockResolvedValue({ ...record, events })
  render(<InvestigationDashboard />)
  await user.click(await screen.findByRole('button', { name: 'View investigation investigation-1' }))
  expect(await screen.findByText('Recorded diagnostic step 7')).not.toBeVisible()
  await user.click(screen.getByText('Explore the recorded event trail'))
  expect(screen.getByText('Recorded diagnostic step 7')).toBeVisible()
  expect(screen.getByText('Recorded diagnostic step 1')).not.toBeVisible()
  await user.click(screen.getByText('Show earlier events · 3'))
  expect(screen.getByText('Recorded diagnostic step 1')).toBeVisible()
  expect(screen.getByText('Recorded diagnostic step 3')).toBeVisible()
})

it('sends optional workload context on explicit start and clears it on mode changes', async () => {
  const user = userEvent.setup()
  render(<InvestigationDashboard />)
  await waitFor(() => expect(screen.getByRole('button', { name: 'Start Investigation' })).toBeEnabled())
  expect(investigationApi.start).not.toHaveBeenCalled()
  const input = screen.getByLabelText('Optional workload context')
  expect(input).toHaveAttribute('maxlength', '2000')
  await user.type(input, '  Exporting a video  ')
  await user.click(screen.getByRole('button', { name: 'Start Investigation' }))
  expect(investigationApi.start).toHaveBeenCalledWith('process', 'capture', null, 'Exporting a video')
  await user.selectOptions(screen.getByLabelText('Investigation monitoring mode'), 'system')
  expect(input).toHaveValue('')
})

it('keeps older findings readable without inventing evidence scores', async () => {
  const user = userEvent.setup()
  render(<InvestigationDashboard />)
  await user.click(await screen.findByRole('button', { name: 'View investigation investigation-1' }))
  expect(await screen.findByRole('heading', { name: 'Evidence scores unavailable' })).toBeVisible()
  expect(screen.queryByRole('meter')).not.toBeInTheDocument()
  expect(screen.getByText(/Legacy model opinion: low/)).toBeVisible()
})

it('explains scores, supporting and contradictory evidence, ML deviations and withheld claims', async () => {
  const factor = { name: 'Metric availability', earned: 18, possible: 30, explanation: 'Only observed values contribute.' }
  const intelligence: NonNullable<Investigation['conclusion']['intelligence']> = {
    version: '7.3.1', scope: 'stored capture', score_disclosure: 'Evidence support, not calibrated probabilities.',
    scores: { data_quality: { value: 60, factors: [factor] }, behavioural_confidence: { value: 80, factors: [factor] }, root_cause_evidence: { value: 20, factors: [factor] } },
    profile: { sample_count: 30, duration_seconds: 30, covered_seconds: 29, gap_count: 0, historical_only: false, stopped_at: record.created_at,
      patterns: [{ kind: 'cpu_recovery', text: 'CPU recovered after the measured burst.', fact_ids: ['metric:cpu_percent'] }], relationships: [],
      facts: [{ id: 'metric:cpu_percent', text: 'Measured CPU burst and recovery.' }, { id: 'metric:rss_bytes', text: 'Resident memory remained stable.' }] },
    workload_context: 'Exporting a video', workload_context_status: 'User-reported context; unverified.', limitations: ['Historical capture; current performance is unknown.'],
    claim_validation: [{ section: 'hypotheses', index: 0, status: 'structured_checks_passed', issues: [], disclosure: 'Interpretation unverified.' }],
    hypothesis_ranking: [{ index: 0, supporting_fact_ids: ['metric:cpu_percent'], contradictory_fact_ids: ['metric:rss_bytes'], support_balance: 0 }],
    ranking_method: 'Distinct supporting facts minus contradictions, not a probability.',
    withheld_claims: [{ section: 'observations', index: 1, status: 'withheld', text: 'Unsupported CPU claim', issues: ['Measurement disagrees with evidence'] }],
    recommendations: [{ text: 'Compare the burst with the export timeline', priority: 'medium', reasoning: 'The measured CPU burst recovered.', expected_benefit: 'Verify workload timing.', verification_steps: ['Repeat the export with idle time.'], fact_ids: [] }],
    diagnostic_alignment: [], unavailable_diagnostics: [{ tool: 'read_authorized_log', status: 'unavailable' }],
    baseline_explanations: [{ anomaly_id: 'outlier-1', model_id: 'original', available: true, training_rows: 60,
      deviations: [{ feature: 'cpu_percent', observed: 90, baseline_mean: 10, baseline_scale: 5, standardized_deviation: 16, imputed_elsewhere_in_episode: false }], limitations: 'Deviation is not feature importance.' }],
  }
  vi.mocked(investigationApi.get).mockResolvedValue({ ...record, conclusion: { intelligence,
    hypotheses: [{ text: 'CPU demand may match the export.', evidence_ids: ['tool:evidence-1'], confidence: 'high', fact_ids: ['metric:cpu_percent'], contradictory_fact_ids: ['metric:rss_bytes'], uncertainties: ['Task timing remains unavailable.'] }],
    recommendations: [{ text: 'Compare operation timings.', evidence_ids: ['tool:evidence-1'], priority: 'medium', verification_steps: ['Capture one repeat.'] }],
  } })
  const user = userEvent.setup()
  render(<InvestigationDashboard />)
  await user.click(await screen.findByRole('button', { name: 'View investigation investigation-1' }))
  expect(await screen.findByRole('meter', { name: 'Data Quality Score' })).toHaveAttribute('aria-valuenow', '60')
  expect(screen.getByRole('meter', { name: 'Root Cause Evidence Score' })).toHaveAttribute('aria-valuenow', '20')
  expect(screen.getByText('Exporting a video')).toBeVisible()
  expect(screen.getByText('Historical capture · v7.3.1')).toBeVisible()
  expect(screen.queryByText(/AI confidence/)).not.toBeInTheDocument()
  await user.click(screen.getAllByText('How this score was calculated')[0])
  expect(screen.getAllByText('Only observed values contribute.')[0]).toBeVisible()
  expect(screen.getByText('Resident memory remained stable.', { selector: 'li' })).toBeVisible()
  expect(screen.getByText('Task timing remains unavailable.')).toBeVisible()
  expect(screen.getByText('Hypothesis 1')).toBeVisible()
  await user.click(screen.getByText('How to verify'))
  expect(screen.getByText('Repeat the export with idle time.')).toBeVisible()
  await user.click(screen.getByText('Verification steps'))
  expect(screen.getByText('Capture one repeat.')).toBeVisible()
  await user.click(screen.getByText(/Outlier outlier-/))
  expect(screen.getByRole('cell', { name: '16.00' })).toBeVisible()
  expect(screen.getByText('Unsupported CPU claim')).not.toBeVisible()
  await user.click(screen.getByText('Review withheld claims'))
  expect(screen.getByText('Unsupported CPU claim')).toBeVisible()
})
