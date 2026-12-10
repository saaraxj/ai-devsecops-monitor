import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { expect, it, vi } from 'vitest'
import { MonitoringWorkbench } from './MonitoringWorkbench'
import type { Metric } from '../services/api'

vi.mock('recharts', async importOriginal => ({
  ...await importOriginal<typeof import('recharts')>(), ResponsiveContainer: () => <div />,
}))
const sample = (id: number): Metric => ({ id, session_id: 'capture', timestamp: new Date(id * 1000).toISOString(), cpu_percent: id * 10, rss_bytes: id * 1024 ** 2, threads: id, process_status: 'running' })

it('freezes only the visible view while new measurements arrive and resumes the latest sample', async () => {
  const user = userEvent.setup()
  const original = [sample(1), sample(2)]
  const view = render(<MonitoringWorkbench metrics={original} scope="capture" />)
  await user.click(screen.getByRole('button', { name: 'Pause view' }))
  view.rerender(<MonitoringWorkbench metrics={[...original, sample(3)]} scope="capture" />)
  expect(screen.getByRole('status')).toHaveTextContent('Capture and recording continue independently')
  expect(within(screen.getByLabelText('CPU utilization chart')).getByText('2 samples')).toBeInTheDocument()
  expect(original).toHaveLength(2)
  await user.click(screen.getByRole('button', { name: 'Resume view' }))
  expect(within(screen.getByLabelText('CPU utilization chart')).getByText('3 samples')).toBeInTheDocument()
  expect(screen.getByRole('slider')).toHaveValue('2')
})

it('selects real sample values with the keyboard and handles an empty window', async () => {
  const user = userEvent.setup()
  const view = render(<MonitoringWorkbench metrics={[]} scope="capture" />)
  expect(screen.getByRole('slider')).toBeDisabled()
  expect(screen.getByRole('button', { name: 'Pause view' })).toBeDisabled()
  view.rerender(<MonitoringWorkbench metrics={[sample(1), sample(2)]} scope="capture" />)
  // jsdom does not implement the browser's range key behavior; exercise its change event.
  const { fireEvent } = await import('@testing-library/react')
  fireEvent.change(screen.getByRole('slider'), { target: { value: '0' } })
  expect(screen.getByText('Selected sample')).toBeInTheDocument()
  expect(screen.getByText('10 %')).toBeInTheDocument()
  await user.click(screen.getByRole('button', { name: 'Pause view' }))
  expect(screen.getByRole('slider')).toHaveValue('1')
})
