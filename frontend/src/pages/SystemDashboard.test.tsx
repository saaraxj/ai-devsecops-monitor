import { act, render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, expect, it, vi } from 'vitest'
import SystemDashboard from './SystemDashboard'
import { systemApi, type SystemSession } from '../services/systemApi'

vi.mock('../services/systemApi', () => ({
  systemApi: { info: vi.fn(), sessions: vi.fn(), start: vi.fn(), stop: vi.fn() },
}))
vi.mock('../components/ReportProgress', () => ({ ReportProgress: () => null }))
vi.mock('../components/MetricChart', () => ({
  MetricChart: ({ title, metrics }: { title: string; metrics: unknown[] }) =>
    <section aria-label={`${title} chart`}>{title}: {metrics.length} samples</section>,
}))

class Socket {
  static instances: Socket[] = []
  onmessage: ((event: { data: string }) => void) | null = null
  close = vi.fn()
  constructor(public url: string) { Socket.instances.push(this) }
}
const session: SystemSession = {
  id: 'system-test', mode: 'system', state: 'running', sample_interval_seconds: 1,
  started_at: new Date().toISOString(), stopped_at: null, error: null,
  baseline_counters: {}, counter_totals: { network: { bytes_sent: 0 }, disk: {} }, counter_coverage: [],
}
const info = { scope: 'system-wide' as const, interfaces: [{ name: 'Ethernet', is_up: true, speed_mbps: 1000 }], storage: [], warnings: [] }

beforeEach(() => {
  vi.resetAllMocks()
  Socket.instances = []
  vi.stubGlobal('WebSocket', Socket)
  vi.mocked(systemApi.info).mockResolvedValue(info)
  vi.mocked(systemApi.sessions).mockResolvedValue({ items: [], total: 0 })
  vi.mocked(systemApi.start).mockResolvedValue(session)
  vi.mocked(systemApi.stop).mockResolvedValue({ ...session, state: 'stopped', stopped_at: new Date().toISOString() })
})

it('starts without a PID, streams system metrics and stops independently', async () => {
  const user = userEvent.setup()
  render(<SystemDashboard />)
  expect(screen.queryByLabelText('Running process')).not.toBeInTheDocument()
  const start = screen.getByRole('button', { name: 'Start system monitoring' })
  await waitFor(() => expect(start).toBeEnabled())
  await user.clear(screen.getByLabelText('System sampling (seconds)'))
  await user.type(screen.getByLabelText('System sampling (seconds)'), '0.5')
  await user.click(start)
  expect(systemApi.start).toHaveBeenCalledWith(0.5)
  const socket = Socket.instances[0]
  expect(socket.url).toContain('/ws/system/sessions/system-test')
  act(() => socket.onmessage?.({ data: JSON.stringify({ type: 'metric', data: {
    id: 1, timestamp: new Date().toISOString(), elapsed_seconds: 0.5,
    per_core_percent: [20, null], network_interfaces: { Ethernet: {} }, storage: [],
    session_deltas: { network: { bytes_sent: 512 }, disk: {} },
    warnings: ['Disk counters unavailable'],
  } }) }))
  expect(screen.getByLabelText('Upload rate chart')).toHaveTextContent('1 samples')
  expect(screen.getByLabelText('Collection notices')).toHaveTextContent('Disk counters unavailable')
  expect(screen.getAllByText('Unavailable').length).toBeGreaterThan(0)
  await user.click(screen.getByRole('button', { name: 'Stop system monitoring' }))
  expect(systemApi.stop).toHaveBeenCalledWith('system-test')
  await waitFor(() => expect(screen.getByRole('status')).toHaveTextContent('stopped'))
})

it('shows backend errors, keeps charts visible and can refresh after recovery', async () => {
  vi.mocked(systemApi.info).mockRejectedValueOnce(new Error('Cannot reach the backend'))
  const user = userEvent.setup()
  render(<SystemDashboard />)
  expect(await screen.findByRole('alert')).toHaveTextContent('Cannot reach the backend')
  expect(screen.getByLabelText('System RAM chart')).toHaveTextContent('0 samples')
  expect(screen.getByRole('button', { name: 'Start system monitoring' })).toBeDisabled()
  await user.click(screen.getByRole('button', { name: 'Refresh system' }))
  await waitFor(() => expect(screen.getByRole('button', { name: 'Start system monitoring' })).toBeEnabled())
  expect(screen.queryByRole('alert')).not.toBeInTheDocument()
})

it('switches monitoring mode through the shared navigation', async () => {
  const changeMode = vi.fn()
  render(<SystemDashboard onModeChange={changeMode} />)
  await userEvent.click(screen.getByRole('button', { name: 'Application Monitoring' }))
  expect(changeMode).toHaveBeenCalledWith('process')
})
