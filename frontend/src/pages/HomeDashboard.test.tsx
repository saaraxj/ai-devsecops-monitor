import { act, render, renderHook, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, expect, it, vi } from 'vitest'
import HomeDashboard from './HomeDashboard'
import { useHomeOverview } from '../hooks/useHomeOverview'
import { usePreferences } from '../ui/preferences'
import type { HomeSnapshot } from '../services/homeApi'

vi.mock('../hooks/useHomeOverview', () => ({ useHomeOverview: vi.fn() }))
vi.mock('../components/HomeVisuals', async original => ({ ...await original<typeof import('../components/HomeVisuals')>(), HomeSparkline: () => <div>Measured sparkline</div> }))
const now = Date.parse('2026-12-08T12:00:00Z')
const stamp = new Date(now).toISOString()
const sample: HomeSnapshot = { scope: 'system-wide', timestamp: stamp, storage_timestamp: stamp, interval_seconds: 5,
  cpu_percent: 20, ram_percent: 30, ram_used_bytes: 1024 ** 3, ram_total_bytes: 4 * 1024 ** 3,
  download_bytes_per_second: 2048, upload_bytes_per_second: 0,
  storage: [{ mountpoint: '/', total_bytes: 100 * 1024 ** 3, used_bytes: 30 * 1024 ** 3, free_bytes: 70 * 1024 ** 3, used_percent: 30 }],
  warnings: [], active_process_sessions: [], active_system_sessions: [] }
const session = { id: 'capture', pid: 12, process_name: 'owned-app', process_create_time: 1, sample_interval_seconds: 1, state: 'running' as const, started_at: new Date(now - 65000).toISOString(), stopped_at: null, error: null }
const report = { id: 'report-2', mode: 'process' as const, session_id: 'capture', version: 2, status: 'completed', created_at: stamp, completed_at: stamp, error: null, investigation_id: null, artifacts: [] }
const finding = { mode: 'process' as const, sessionId: 'capture', anomaly: { id: 'finding', timestamp: stamp, ended_at: stamp, kind: 'cpu_spike', metrics: ['cpu_percent'], severity: 'High', method: 'Rule-Based', explanation: 'Recorded historical CPU spike.', evidence: {}, ml_score: null } }
const handlers = () => ({ onModeChange: vi.fn(), onOpenSession: vi.fn(), onOpenFinding: vi.fn(), onOpenReport: vi.fn() })
const state = () => ({ snapshot: sample, series: [sample], activity: { sessions: [{ mode: 'process' as const, session }], reports: [report], findings: [finding], notices: [], checkedCaptures: 1, loadedAt: stamp }, error: null, activityError: null, loading: false, refreshing: false, now, refresh: vi.fn() })
beforeEach(() => { vi.resetAllMocks(); localStorage.clear(); localStorage.setItem('appmonitor.motion', 'reduced'); vi.mocked(useHomeOverview).mockReturnValue(state()) })

it('shows measured metrics, a transparent score, storage capacity and freshness', async () => {
  render(<HomeDashboard {...handlers()} />)
  expect(screen.getByRole('heading', { name: 'Your PC, at a glance' })).toBeVisible()
  expect(screen.getByRole('meter', { name: 'PC performance score' })).toHaveAttribute('aria-valuenow', '100')
  expect(screen.getByLabelText('Home RAM')).toHaveTextContent('1 GiB / 4 GiB')
  expect(screen.getByLabelText('Home storage')).toHaveTextContent('70 GiB')
  expect(screen.getByLabelText('Home network')).toHaveTextContent('2')
  expect(screen.getByRole('status')).toHaveTextContent('Live snapshot')
  await userEvent.click(screen.getByText('How this score is calculated'))
  expect(screen.getByRole('columnheader', { name: 'Points lost' })).toBeVisible()
})
it('routes every quick action to the existing workflow without starting work', async () => {
  const props = handlers()
  render(<HomeDashboard {...props} />)
  for (const [name, mode] of [['Monitor an application', 'process'], ['Monitor system and network', 'system'], ['Investigate an issue', 'investigation'], ['View reports', 'reports']]) {
    await userEvent.click(screen.getByRole('button', { name: new RegExp(name) }))
    expect(props.onModeChange).toHaveBeenLastCalledWith(mode)
  }
})
it('opens active captures, historical findings and the exact report version', async () => {
  const props = handlers()
  vi.mocked(useHomeOverview).mockReturnValue({ ...state(), snapshot: { ...sample, active_process_sessions: [session] } })
  render(<HomeDashboard {...props} />)
  const active = screen.getByLabelText('Active monitoring sessions')
  expect(active).toHaveTextContent('1m 5s')
  await userEvent.click(within(active).getByRole('button', { name: 'Open active process session capture' }))
  expect(props.onOpenSession).toHaveBeenCalledWith({ mode: 'process', session })
  await userEvent.click(screen.getByRole('button', { name: 'Review historical anomaly finding' }))
  expect(props.onOpenFinding).toHaveBeenCalledWith(finding)
  await userEvent.click(within(screen.getByLabelText('Activity filter')).getByRole('button', { name: 'Show recent reports' }))
  await userEvent.click(screen.getByRole('button', { name: 'Open report report-2' }))
  expect(props.onOpenReport).toHaveBeenCalledWith(report)
  expect(screen.getByLabelText('Smart insights')).toHaveTextContent('does not establish a current problem')
})
it('withholds score/current insights on disconnection while preserving labelled historical activity', () => {
  vi.mocked(useHomeOverview).mockReturnValue({ ...state(), error: 'Cannot reach the backend' })
  render(<HomeDashboard {...handlers()} />)
  expect(screen.getByRole('alert')).toHaveTextContent('Cannot reach the backend')
  expect(screen.getByRole('meter', { name: 'PC performance score' })).not.toHaveAttribute('aria-valuenow')
  expect(screen.getByText('Current insights need fresh', { exact: false })).toBeVisible()
  expect(screen.getByText('Recorded historical CPU spike.')).toBeVisible()
})
it('handles missing live data and empty history without fabricated healthy results', () => {
  vi.mocked(useHomeOverview).mockReturnValue({ ...state(), snapshot: undefined, series: [], activity: { ...state().activity, sessions: [], reports: [], findings: [] } })
  render(<HomeDashboard {...handlers()} />)
  expect(screen.getByText('Insufficient current data')).toBeVisible()
  expect(screen.getByText('No activity in this recent window yet.', { exact: false })).toBeVisible()
  expect(screen.getByLabelText('Home storage')).toHaveTextContent('unavailable')
})
it('keeps saved greeting preferences and removes personalization controls from Home', () => {
  localStorage.setItem('appmonitor.displayName', 'Ari')
  render(<HomeDashboard {...handlers()} />)
  expect(screen.getByText(/Good (morning|afternoon|evening), Ari/)).toBeVisible()
  expect(screen.queryByRole('button', { name: 'Personalize' })).not.toBeInTheDocument()
  expect(screen.queryByLabelText('What should we call you? (optional)')).not.toBeInTheDocument()
  expect(screen.getByRole('button', { name: 'Refresh Home' })).toBeVisible()
})

it('updates the mounted greeting from the shared Settings preference store', () => {
  const { result } = renderHook(usePreferences)
  render(<HomeDashboard {...handlers()} />)
  act(() => { result.current.setDisplayName('Ari') })
  expect(screen.getByText(/Good (morning|afternoon|evening), Ari/)).toBeVisible()
  expect(localStorage.getItem('appmonitor.displayName')).toBe('Ari')
  act(() => { result.current.setDisplayName('') })
  expect(screen.getByText(/Good (morning|afternoon|evening), there\./)).toBeVisible()
})

it('reflects name changes from another browser tab', () => {
  localStorage.setItem('appmonitor.displayName', 'Ari')
  render(<HomeDashboard {...handlers()} />)
  act(() => {
    localStorage.setItem('appmonitor.displayName', 'Sam')
    window.dispatchEvent(new StorageEvent('storage', { key: 'appmonitor.displayName', newValue: 'Sam' }))
  })
  expect(screen.getByText(/Good (morning|afternoon|evening), Sam/)).toBeVisible()
})

it('keeps a visit-only greeting across navigation when storage is unavailable', () => {
  const { result } = renderHook(usePreferences)
  const read = vi.spyOn(Storage.prototype, 'getItem').mockImplementation(() => { throw new Error('Storage disabled') })
  const write = vi.spyOn(Storage.prototype, 'setItem').mockImplementation(() => { throw new Error('Storage disabled') })
  try {
    let persisted = true
    act(() => { persisted = result.current.setDisplayName('Visit name') })
    expect(persisted).toBe(false)
    const home = render(<HomeDashboard {...handlers()} />)
    expect(screen.getByText(/Good (morning|afternoon|evening), Visit name/)).toBeVisible()
    home.unmount()
    render(<HomeDashboard {...handlers()} />)
    expect(screen.getByText(/Good (morning|afternoon|evening), Visit name/)).toBeVisible()
  } finally {
    read.mockRestore(); write.mockRestore()
    act(() => { result.current.setDisplayName('') })
  }
})
