import { act, render, renderHook, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, expect, it, vi } from 'vitest'
import SettingsDashboard from './SettingsDashboard'
import { usePreferences } from '../ui/preferences'
import { investigationApi } from '../services/investigationApi'
import { reportApi } from '../services/reportApi'

vi.mock('../services/investigationApi', () => ({ investigationApi: { status: vi.fn() } }))
vi.mock('../services/reportApi', () => ({ reportApi: { status: vi.fn() } }))

beforeEach(() => {
  vi.resetAllMocks()
  localStorage.clear()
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
  expect(screen.getByText('AppMonitor AI v1.1.0')).toBeVisible()
  expect(await screen.findByText('Backend key configured;', { exact: false })).toHaveTextContent('verified only by an actual investigation')
  expect(screen.getByLabelText('Report configuration')).toHaveTextContent('never request Gemini')
  expect(within(screen.getByRole('region', { name: 'AI configuration' })).queryByRole('textbox')).not.toBeInTheDocument()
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


it('edits the existing saved dashboard name and persists the trimmed preference across remounts', async () => {
  localStorage.setItem('appmonitor.displayName', 'Ari')
  const user = userEvent.setup()
  const settings = render(<SettingsDashboard />)
  const section = screen.getByRole('region', { name: 'Dashboard Personalization' })
  expect(section).toHaveTextContent('Greeting name: Ari')
  const personalize = within(section).getByRole('button', { name: 'Personalize' })
  expect(personalize).toHaveAttribute('aria-expanded', 'false')
  await user.click(personalize)
  const name = screen.getByLabelText('What should we call you? (optional)')
  expect(name).toHaveValue('Ari')
  await user.clear(name)
  await user.type(name, '  Sam  ')
  await user.click(screen.getByRole('button', { name: 'Save name' }))
  expect(localStorage.getItem('appmonitor.displayName')).toBe('Sam')
  expect(within(section).getByRole('status')).toHaveTextContent('Name saved on this device.')
  expect(personalize).toHaveAttribute('aria-expanded', 'false')
  settings.unmount()
  render(<SettingsDashboard />)
  await user.click(screen.getByRole('button', { name: 'Personalize' }))
  expect(screen.getByLabelText('What should we call you? (optional)')).toHaveValue('Sam')
})

it('cancels unsaved edits and allows clearing the optional greeting name', async () => {
  localStorage.setItem('appmonitor.displayName', 'Ari')
  const user = userEvent.setup()
  render(<SettingsDashboard />)
  await user.click(screen.getByRole('button', { name: 'Personalize' }))
  await user.clear(screen.getByLabelText('What should we call you? (optional)'))
  await user.type(screen.getByLabelText('What should we call you? (optional)'), 'Unsaved')
  await user.click(screen.getByRole('button', { name: 'Cancel' }))
  expect(localStorage.getItem('appmonitor.displayName')).toBe('Ari')
  await user.click(screen.getByRole('button', { name: 'Personalize' }))
  expect(screen.getByLabelText('What should we call you? (optional)')).toHaveValue('Ari')
  await user.clear(screen.getByLabelText('What should we call you? (optional)'))
  await user.click(screen.getByRole('button', { name: 'Save name' }))
  expect(localStorage.getItem('appmonitor.displayName')).toBe('')
  expect(screen.getByRole('region', { name: 'Dashboard Personalization' })).toHaveTextContent('No name set')
})

it('preserves the existing forty-character limit', async () => {
  const user = userEvent.setup()
  render(<SettingsDashboard />)
  await user.click(screen.getByRole('button', { name: 'Personalize' }))
  const name = screen.getByLabelText('What should we call you? (optional)')
  expect(name).toHaveAttribute('maxlength', '40')
  await user.type(name, 'A'.repeat(45))
  await user.click(screen.getByRole('button', { name: 'Save name' }))
  expect(localStorage.getItem('appmonitor.displayName')).toBe('A'.repeat(40))
})

it('discloses visit-only personalization when browser storage rejects saving', async () => {
  const user = userEvent.setup()
  const { result } = renderHook(usePreferences)
  render(<SettingsDashboard />)
  const write = vi.spyOn(Storage.prototype, 'setItem').mockImplementation(() => { throw new Error('Storage disabled') })
  try {
    await user.click(screen.getByRole('button', { name: 'Personalize' }))
    await user.type(screen.getByLabelText('What should we call you? (optional)'), 'Visit name')
    await user.click(screen.getByRole('button', { name: 'Save name' }))
    expect(screen.getByRole('region', { name: 'Dashboard Personalization' })).toHaveTextContent('Greeting name: Visit name')
    expect(screen.getByText('Name kept for this visit; browser storage is unavailable.')).toBeVisible()
  } finally {
    write.mockRestore()
    act(() => { result.current.setDisplayName('') })
  }
})
