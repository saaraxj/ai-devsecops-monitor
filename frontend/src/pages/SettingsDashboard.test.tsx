import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, expect, it, vi } from 'vitest'
import SettingsDashboard from './SettingsDashboard'
import { investigationApi } from '../services/investigationApi'
import { reportApi } from '../services/reportApi'

vi.mock('../services/investigationApi', () => ({ investigationApi: { status: vi.fn() } }))
vi.mock('../services/reportApi', () => ({ reportApi: { status: vi.fn() } }))

beforeEach(() => {
  vi.resetAllMocks()
  vi.mocked(investigationApi.status).mockResolvedValue({
    configured: true, model: 'configured-model', reason: null,
    capabilities: { logs: [], projects: [], bandit_available: true, semgrep_available: false, actions: [] },
    limits: { rounds: 4, tool_calls: 8, seconds: 150 },
  })
  vi.mocked(reportApi.status).mockResolvedValue({
    automatic: true, new_ai_investigations: false, reason: null, artifact_storage: 'SQLite',
    analysis_wait_seconds: 60, investigation_wait_seconds: 60,
  })
})

it('shows safe read-only configuration without claiming a live provider connection', async () => {
  render(<SettingsDashboard />)
  expect(await screen.findByText('Backend key configured;', { exact: false })).toHaveTextContent('verified only by an actual investigation')
  expect(screen.getByLabelText('Report configuration')).toHaveTextContent('never request Gemini')
  expect(screen.queryByRole('textbox')).not.toBeInTheDocument()
  expect(screen.getByText('configured-model')).toBeInTheDocument()
})

it('shows backend failure and recovers on Refresh', async () => {
  vi.mocked(investigationApi.status).mockRejectedValueOnce(new Error('Backend offline'))
  render(<SettingsDashboard />)
  expect(await screen.findByRole('alert')).toHaveTextContent('Backend offline')
  await userEvent.click(screen.getByRole('button', { name: 'Refresh configuration' }))
  await waitFor(() => expect(screen.queryByRole('alert')).not.toBeInTheDocument())
  expect(await screen.findByText('configured-model')).toBeInTheDocument()
})

it('home navigation preserves mounted monitoring views and history targets the correct section', async () => {
  const mode = vi.fn()
  render(<SettingsDashboard onModeChange={mode} />)
  await screen.findByText('configured-model')
  await userEvent.click(screen.getByRole('link', { name: 'AppMonitor AI home' }))
  expect(mode).toHaveBeenCalledWith('home')
  expect(screen.getByRole('link', { name: 'Session history' })).toHaveAttribute('href', '#configuration')
})

it('persists appearance and animation preferences without changing backend configuration', async () => {
  localStorage.clear()
  const user = userEvent.setup()
  render(<SettingsDashboard />)
  await screen.findByText('configured-model')
  await user.click(screen.getByRole('button', { name: 'Dark' }))
  expect(localStorage.getItem('appmonitor.theme')).toBe('dark')
  expect(document.documentElement).toHaveAttribute('data-theme', 'dark')
  await user.click(screen.getByRole('button', { name: 'Light' }))
  expect(document.documentElement).toHaveAttribute('data-theme', 'light')
  await user.click(screen.getByRole('checkbox', { name: 'Interface animations' }))
  expect(localStorage.getItem('appmonitor.motion')).toBe('reduced')
  expect(investigationApi.status).toHaveBeenCalledTimes(1)
  localStorage.clear()
})
