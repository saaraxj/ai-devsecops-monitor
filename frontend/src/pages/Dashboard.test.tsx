import { act, render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import Dashboard from './Dashboard'
import { api, type Session } from '../services/api'

vi.mock('../services/api', async importOriginal => ({
  ...await importOriginal<typeof import('../services/api')>(),
  api: { processes: vi.fn(), sessions: vi.fn(), start: vi.fn(), stop: vi.fn() },
}))
vi.mock('../components/ReportProgress', () => ({ ReportProgress: () => null }))
vi.mock('../components/MetricChart', () => ({
  MetricChart: ({ title, metrics }: { title: string; metrics: unknown[] }) =>
    <section aria-label={`${title} chart`}>{title}: {metrics.length} samples</section>,
}))

class TestSocket {
  static instances: TestSocket[] = []
  onopen: (() => void) | null = null
  onmessage: ((event: { data: string }) => void) | null = null
  onclose: (() => void) | null = null
  close = vi.fn()
  constructor(public url: string) { TestSocket.instances.push(this) }
}
const process = { pid: 123, name: 'test-python', create_time: 100, username: 'tester' }
const running: Session = {
  id: 'test-session', pid: 123, process_name: 'test-python', process_create_time: 100,
  sample_interval_seconds: 1, started_at: new Date().toISOString(), stopped_at: null,
  state: 'running', error: null,
}

beforeEach(() => {
  vi.resetAllMocks()
  TestSocket.instances = []
  vi.stubGlobal('WebSocket', TestSocket)
  vi.mocked(api.processes).mockResolvedValue([process])
  vi.mocked(api.sessions).mockResolvedValue({ items: [], total: 0, offset: 0, limit: 10 })
  vi.mocked(api.start).mockResolvedValue(running)
  vi.mocked(api.stop).mockResolvedValue({ ...running, state: 'stopped', stopped_at: new Date().toISOString() })
})

describe('Dashboard', () => {
  it('selects a discovered process, starts, streams, deduplicates and stops', async () => {
    const user = userEvent.setup()
    render(<Dashboard />)
    expect(screen.getByRole('button', { name: 'Start monitoring' })).toBeDisabled()
    await screen.findByRole('option', { name: /test-python/ })
    await user.selectOptions(screen.getByLabelText('Running process'), '123:100')
    await user.click(screen.getByRole('button', { name: 'Start monitoring' }))
    expect(api.start).toHaveBeenCalledWith(process, 1)
    const ws = TestSocket.instances[0]
    expect(ws.url).toContain('/ws/sessions/test-session?after_id=0')
    const event = { type: 'metric', data: { id: 1, session_id: running.id,
      timestamp: new Date().toISOString(), cpu_percent: 12, rss_bytes: 1024, threads: 2, process_status: 'running' } }
    act(() => {
      ws.onopen?.()
      ws.onmessage?.({ data: JSON.stringify(event) })
      ws.onmessage?.({ data: JSON.stringify(event) })
    })
    expect(screen.getByLabelText('CPU utilization chart')).toHaveTextContent('1 samples')
    expect(screen.getByRole('status')).toHaveTextContent('running')
    await user.click(screen.getByRole('button', { name: /^Stop$/ }))
    await waitFor(() => expect(screen.getByRole('status')).toHaveTextContent('stopped'))
    expect(api.stop).toHaveBeenCalledWith('test-session')
  })

  it('shows process discovery errors without inventing processes', async () => {
    vi.mocked(api.processes).mockRejectedValue(new Error('Backend unavailable'))
    render(<Dashboard />)
    expect(await screen.findByRole('alert')).toHaveTextContent('Backend unavailable')
    expect(screen.getByRole('button', { name: 'Start monitoring' })).toBeDisabled()
  })

  it('shows empty search results', async () => {
    const user = userEvent.setup()
    render(<Dashboard />)
    await screen.findByRole('option', { name: /test-python/ })
    await user.type(screen.getByLabelText('Search processes'), 'not-found')
    expect(screen.getByText('No accessible processes match this search.')).toBeInTheDocument()
  })

  it('shows permission-denied start errors', async () => {
    vi.mocked(api.start).mockRejectedValue(new Error('Permission denied for this process'))
    const user = userEvent.setup()
    render(<Dashboard />)
    await screen.findByRole('option', { name: /test-python/ })
    await user.selectOptions(screen.getByLabelText('Running process'), '123:100')
    await user.click(screen.getByRole('button', { name: 'Start monitoring' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('Permission denied')
  })
})
