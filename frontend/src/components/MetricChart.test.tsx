import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, expect, it, vi } from 'vitest'
import { MetricChart } from './MetricChart'
import { HistoryChart } from './HistoryChart'
import type { Analysis } from '../services/analyticsApi'

// Chart dimensions are supplied by the real browser suites; retain the card DOM here.
vi.mock('recharts', async importOriginal => ({
  ...await importOriginal<typeof import('recharts')>(), ResponsiveContainer: () => <div />,
}))
beforeEach(() => localStorage.clear())

it('changes the visible sample window and exposes measured values without altering missing data', async () => {
  const user = userEvent.setup()
  const metrics = Array.from({ length: 65 }, (_, index) => ({ timestamp: new Date(1000 * index).toISOString(), cpu_percent: index === 64 ? null : index }))
  render(<MetricChart title="CPU utilization" unit="%" field="cpu_percent" color="#087f8c" metrics={metrics} />)
  const card = screen.getByLabelText('CPU utilization chart')
  expect(within(card).getByText('65 samples')).toBeInTheDocument()
  await user.selectOptions(screen.getByRole('combobox', { name: 'CPU utilization visible samples' }), '60')
  expect(within(card).getByText('60 samples')).toBeInTheDocument()
  await user.click(screen.getByText('Sample details'))
  expect(within(card).getByRole('table')).toHaveTextContent('Unavailable')
  expect(within(card).getByRole('table')).toHaveTextContent('63.00')
  expect(screen.queryByRole('meter')).not.toBeInTheDocument()
})

it('shows valid zero values, reserves bounded gauges for system metrics and supports contextual help', async () => {
  const user = userEvent.setup()
  const view = render(<MetricChart title="System CPU" unit="%" field="cpu_percent" color="#087f8c" metrics={[{ timestamp: '2026-12-07T00:00:00Z', cpu_percent: 0 }]} />)
  expect(screen.getByRole('meter', { name: 'System CPU performance gauge' })).toHaveAttribute('aria-valuenow', '0')
  const help = screen.getByRole('button', { name: 'About System CPU' })
  await user.click(help)
  expect(help).toHaveAttribute('aria-expanded', 'true')
  expect(help).toHaveAccessibleDescription(/0 to 100%/)
  await user.keyboard('{Escape}')
  expect(help).toHaveAttribute('aria-expanded', 'false')
  view.rerender(<MetricChart title="CPU utilization" unit="%" field="cpu_percent" color="#087f8c" metrics={[{ timestamp: '2026-12-07T00:00:00Z', cpu_percent: 250 }]} />)
  expect(screen.getByRole('img', { name: 'CPU utilization: 250.0 %' })).toBeInTheDocument()
  expect(screen.queryByRole('meter')).not.toBeInTheDocument()
})

it('keeps empty and unavailable chart states distinct', () => {
  const view = render(<MetricChart title="Threads" unit="threads" field="threads" color="#b26720" metrics={[] as { timestamp: string; threads: number | null }[]} />)
  expect(screen.getByText('Waiting for measured samples')).toBeInTheDocument()
  view.rerender(<MetricChart title="Threads" unit="threads" field="threads" color="#b26720" metrics={[{ timestamp: '2026-12-07T00:00:00Z', threads: null }]} />)
  expect(screen.getByText('Measurement unavailable')).toBeInTheDocument()
  expect(screen.queryByRole('img')).not.toBeInTheDocument()
})

it('lets the reader toggle historical overlays and choose a sample window', async () => {
  const analysis: Analysis = { status: 'complete', error: null, generated_at: null, config: {}, ml_status: {}, summary: {
    moving_window_seconds: 5, metrics: {}, series: [{ timestamp: '2026-12-07T00:00:00Z', cpu_percent: 2, cpu_percent_moving_average: 2 }],
  } }
  render(<HistoryChart analysis={analysis} field="cpu_percent" anomalies={[]} />)
  await userEvent.click(screen.getByRole('button', { name: 'Moving mean' }))
  expect(screen.getByRole('button', { name: 'Moving mean' })).toHaveAttribute('aria-pressed', 'false')
  expect(screen.getByRole('img')).toHaveAccessibleName(/observed values/)
  await userEvent.click(screen.getByRole('button', { name: 'Anomaly markers' }))
  expect(screen.getByRole('img')).toHaveAccessibleName(/markers hidden/)
  await userEvent.selectOptions(screen.getByRole('combobox', { name: 'Historical visible samples' }), '60')
  expect(screen.getByRole('combobox', { name: 'Historical visible samples' })).toHaveValue('60')
})
