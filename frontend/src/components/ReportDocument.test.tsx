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
