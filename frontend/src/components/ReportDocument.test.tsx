import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { expect, it } from 'vitest'
import { ReportDocument } from './ReportDocument'
import type { ReadableReport, ReportPreview } from '../services/reportApi'

function example(mode: 'process' | 'system'): ReportPreview {
  const sections: ReadableReport['sections'] = [
    { number: 1, title: 'Executive Summary', paragraphs: ['Average CPU usage was 24.5%. [M1]'],
      cards: [], tables: [], graphs: [], items: [] },
    { number: 3, title: 'Key Performance Indicators', paragraphs: ['P95 describes recorded readings.'],
      cards: [{ label: 'CPU usage · average', value: '24.5%', detail: mode === 'process' ? 'Selected application; one logical CPU' : 'Whole host', reference: 'M1' }],
      tables: [], graphs: [], items: [] },
    { number: 4, title: 'Performance Analysis with Graphs', paragraphs: [], cards: [], tables: [],
      graphs: [{ name: 'cpu_percent', title: 'CPU usage', caption: 'CPU usage averaged 24.5%; the fitted trend was rising.',
        reference: 'M1', scope: mode === 'process' ? 'Application' : 'Whole host' }], items: [] },
    { number: 6, title: 'AI Root Cause Analysis', paragraphs: ['No validated AI findings available.'],
      cards: [], tables: [], graphs: [], items: [] },
    { number: 7, title: 'Security and Diagnostic Findings', paragraphs: [], cards: [], graphs: [], items: [],
      tables: [{ title: 'Diagnostic outcomes', columns: ['Ref', 'Diagnostic', 'Outcome'],
        rows: [['D1', 'Authorized application log', 'Denied'], ['D2', 'Source security scan', 'Unavailable']] }] },
    { number: 10, title: 'Technical Appendix', paragraphs: [], cards: [], graphs: [], items: [], tables: [] },
  ]
  return {
    report: { id: 'immutable', mode, session_id: 'session', version: 1, status: 'completed',
      created_at: '', completed_at: '', error: null, investigation_id: null,
      artifacts: [{ id: 'figure', name: 'cpu_percent', kind: 'figure', bytes: 50, sha256: 'hash' }] },
    presentation: { schema_version: 2, title: 'Performance & Investigation Report',
      subtitle: mode === 'process' ? 'Application Monitoring' : 'System & Network Monitoring',
      generated_at: '06 Dec 2026, 13:00:00 UTC', sections, references: [] },
    snapshot: { mode, generated_at: '', session: { id: 'original-uuid' }, summary: {},
      analysis: { status: 'complete', config: {}, ml_status: {} }, anomalies: { total: 0, limit: 500, items: [] },
      latest_metrics: {}, storage: [], limitations: [], investigation: { status: 'unavailable' } },
  }
}

for (const mode of ['process', 'system'] as const) {
  it(mode + ' renders readable KPIs, graph interpretation, references and distinct diagnostic outcomes', () => {
    render(<ReportDocument preview={example(mode)} />)
    const article = screen.getByRole('article', { name: 'Report preview' })
    expect(within(article).getByRole('heading', { name: /Executive Summary/ })).toBeInTheDocument()
    expect(within(article).getByText('24.5%', { exact: true })).toBeInTheDocument()
    expect(within(article).getByText('CPU usage averaged 24.5%; the fitted trend was rising.')).toBeInTheDocument()
    expect(within(article).getByText('Denied')).toBeInTheDocument()
    expect(within(article).getByText('Unavailable')).toBeInTheDocument()
    expect(within(article).getByText('Generated 06 Dec 2026, 13:00:00 UTC')).toBeInTheDocument()
    expect(within(article).getByRole('img')).toHaveAccessibleName('CPU usage report graph with anomaly markers')
    expect(article.querySelector('pre')).not.toBeVisible()
  })
}

it('keeps identifiers and raw records collapsed until requested', async () => {
  render(<ReportDocument preview={example('process')} />)
  const raw = document.querySelector('pre')!
  expect(raw).not.toBeVisible()
  await userEvent.click(screen.getByText('Detailed technical evidence · redacted saved records'))
  expect(raw).toBeVisible()
  expect(raw).toHaveTextContent('original-uuid')
})

it('explains legacy immutable PDFs and handles absent presentation without a blank screen', () => {
  const preview = example('system')
  preview.legacy_layout = true
  const { rerender } = render(<ReportDocument preview={preview} />)
  expect(screen.getByText('The downloaded PDF keeps its original layout;', { exact: false })).toBeInTheDocument()
  delete preview.presentation
  rerender(<ReportDocument preview={preview} />)
  expect(screen.getByText('Readable presentation was not returned', { exact: false })).toBeInTheDocument()
})

it('renders v3 saved scores, ranked evidence, priorities and verification without inventing missing scores', async () => {
  const preview = example('system')
  preview.presentation = { ...preview.presentation!, schema_version: 3, title: 'Intelligent Performance Report', sections: [
    { number: 1, title: 'Intelligent Executive Summary', paragraphs: ['Saved evidence support, not probabilities.'], cards: [], graphs: [], tables: [], items: [],
      scores: [
        { key: 'data_quality', label: 'Data Quality Score', value: null, factors: [], detail: 'Not available in this saved investigation.', reference: 'I1' },
        { key: 'root_cause_evidence', label: 'Root Cause Evidence Score', value: 0, factors: [{ name: 'Causal verification', earned: 0, possible: 45, explanation: 'No causal intervention was performed.' }], detail: 'Not a probability.', reference: 'I1' },
      ] },
    { number: 2, title: 'AI Root Cause Analysis', paragraphs: ['Ranking from the saved investigation.'], cards: [], graphs: [], tables: [], items: [
      { title: 'Rank 1 · unverified', kind: 'ai_hypothesis', text: 'Demand may match the selected workload.', reference: 'D1', impact: 'Impact not established.',
        supporting: [{ text: 'CPU recovered after the burst.', reference: 'F1' }], contradictory: [{ text: 'Memory remained stable.', reference: 'F2' }], uncertainties: ['Workload timing unavailable.'] },
    ] },
    { number: 5, title: 'Prioritized Action Plan', paragraphs: [], cards: [], graphs: [], tables: [], items: [
      { title: 'Saved AI recommendation', text: 'Compare the workload timeline.', priority: 'high', badge: 'high priority', reasoning: 'A burst was measured.', expected_benefit: 'Verify repeatability.', verification_steps: ['Repeat with idle time.'], reference: 'D1' },
    ] },
    { number: 7, title: 'Technical Appendix', paragraphs: [], cards: [], graphs: [], tables: [], items: [] },
  ] }
  render(<ReportDocument preview={preview} />)
  expect(screen.queryByRole('meter', { name: 'Data Quality Score' })).not.toBeInTheDocument()
  expect(screen.getByText('Not available', { exact: true })).toBeVisible()
  expect(screen.getByRole('meter', { name: 'Root Cause Evidence Score' })).toHaveAttribute('aria-valuenow', '0')
  await userEvent.click(screen.getByText('How this score was calculated'))
  expect(screen.getByText('No causal intervention was performed.')).toBeVisible()
  expect(screen.getByText('CPU recovered after the burst. [F1]')).toBeVisible()
  expect(screen.getByText('Memory remained stable. [F2]')).toBeVisible()
  expect(screen.getByText(/Workload timing unavailable/)).toBeVisible()
  expect(screen.getByText('high priority')).toHaveClass('priority-high')
  await userEvent.click(screen.getByText('Verification steps'))
  expect(screen.getByText('Repeat with idle time.')).toBeVisible()
  expect(document.querySelector('pre')).not.toBeVisible()
  await userEvent.click(screen.getByText('Detailed technical evidence · redacted saved records'))
  expect(document.querySelector('pre')).toBeVisible()
})

it('labels stored v2 layouts without converting or scoring their contents', () => {
  render(<ReportDocument preview={example('process')} />)
  expect(screen.queryByRole('meter')).not.toBeInTheDocument()
  expect(screen.getByText('This saved report uses an earlier presentation layout.', { exact: false })).toBeVisible()
  expect(screen.getByText('The downloaded PDF keeps its original layout;', { exact: false })).toBeVisible()
  expect(screen.getByRole('heading', { name: /Key Performance Indicators/ })).toBeVisible()
})

for (const mode of ['process', 'system'] as const) {
  it(mode + ' presents the compact saved layout, actions and full evidence access', async () => {
    const preview = example(mode)
    preview.presentation = { ...preview.presentation!, schema_version: 4, sections: [
      { number: 1, title: 'Intelligent Executive Summary', paragraphs: ['12 saved anomalies in 2 groups.'], cards: [], scores: [], items: [], tables: [], graphs: [] },
      { number: 2, title: 'AI Findings and Root Cause Analysis', paragraphs: ['Measured CPU recovery; cause remains unverified.'], cards: [], items: [], tables: [], graphs: [] },
      { number: 3, title: 'Prioritized Action Plan', paragraphs: [], cards: [], items: [], graphs: [], tables: [
        { title: 'Prioritized actions', columns: ['Action', 'Recommendation', 'Reason / benefit', 'Verification', 'Evidence'], rows: [['R1 · high', 'Repeat the bounded workload', 'A CPU burst was measured.\nCheck repeatability.', 'Compare the next capture', 'F1']] },
      ] },
      { number: 4, title: 'Performance Trends and Anomaly Timeline', paragraphs: [], cards: [], items: [], tables: [], graphs: [] },
      { number: 5, title: 'Consolidated ML and Rule-Based Findings', paragraphs: [], cards: [], items: [], tables: [], graphs: [] },
      { number: 6, title: 'Key Statistics and Diagnostic Limitations', paragraphs: [], cards: [], items: [], tables: [], graphs: [] },
    ] }
    render(<ReportDocument preview={preview} />)
    expect(screen.queryByText('This saved report uses an earlier presentation layout.', { exact: false })).not.toBeInTheDocument()
    const contents = within(screen.getByRole('navigation', { name: 'Report contents' })).getAllByRole('link')
    expect(contents[2]).toHaveAttribute('href', '#report-section-3')
    expect(contents[2]).toHaveTextContent('Prioritized Action Plan')
    expect(screen.getByText('R1 · high')).toHaveClass('priority-high')
    expect(screen.getByText('Compare the next capture')).toBeVisible()
    expect(screen.getByText('No numeric samples are available for graphs.')).toBeVisible()
    expect(document.querySelector('pre')).not.toBeVisible()
    await userEvent.click(screen.getByText('Detailed technical evidence · redacted saved records'))
    expect(document.querySelector('pre')).toBeVisible()
    expect(document.querySelector('pre')).toHaveTextContent('original-uuid')
  })
}
