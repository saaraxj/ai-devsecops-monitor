import { act, render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, expect, it, vi } from 'vitest'
import { AppShell, PageLayout } from './AppShell'

let dark = true
const changeListeners = new Set<() => void>()
beforeEach(() => {
  localStorage.clear()
  dark = true
  changeListeners.clear()
  vi.stubGlobal('matchMedia', vi.fn(() => ({
    matches: dark,
    addEventListener: (_: string, listener: () => void) => changeListeners.add(listener),
    removeEventListener: (_: string, listener: () => void) => changeListeners.delete(listener),
  })))
  vi.stubGlobal('scrollTo', vi.fn())
})

it('applies system theme, persists a manual override and restores it after remount', async () => {
  const first = render(<AppShell mode="process">Monitoring</AppShell>)
  expect(document.documentElement).toHaveAttribute('data-theme', 'dark')
  await userEvent.click(screen.getByRole('button', { name: 'Switch to light theme' }))
  expect(localStorage.getItem('appmonitor.theme')).toBe('light')
  expect(document.documentElement).toHaveAttribute('data-theme', 'light')
  first.unmount()
  render(<AppShell mode="process">Monitoring</AppShell>)
  expect(document.documentElement).toHaveAttribute('data-theme', 'light')
  act(() => { dark = false; changeListeners.forEach(listener => listener()) })
  expect(document.documentElement).toHaveAttribute('data-theme', 'light')
})

it('responds to OS and other-tab preference changes, including reduced motion', async () => {
  render(<AppShell mode="process">Monitoring</AppShell>)
  act(() => { dark = false; changeListeners.forEach(listener => listener()) })
  expect(document.documentElement).toHaveAttribute('data-theme', 'light')
  act(() => {
    localStorage.setItem('appmonitor.theme', 'dark')
    localStorage.setItem('appmonitor.motion', 'reduced')
    window.dispatchEvent(new StorageEvent('storage'))
  })
  expect(document.documentElement).toHaveAttribute('data-theme', 'dark')
  expect(document.documentElement).toHaveAttribute('data-motion', 'reduced')
})

it('keeps navigation accessible when collapsed and persists its state', async () => {
  const navigate = vi.fn()
  const view = render(<AppShell mode="system" onModeChange={navigate}>System capture</AppShell>)
  await userEvent.click(screen.getByRole('button', { name: 'Collapse sidebar' }))
  expect(screen.getByRole('button', { name: 'Expand sidebar' })).toHaveAttribute('aria-expanded', 'false')
  expect(localStorage.getItem('appmonitor.sidebar')).toBe('collapsed')
  expect(screen.getByRole('button', { name: 'System & Network Monitoring' })).toHaveAttribute('aria-current', 'page')
  await userEvent.click(screen.getByRole('button', { name: 'Analytics' }))
  expect(navigate).toHaveBeenCalledWith('analytics')
  view.rerender(<AppShell mode="analytics" onModeChange={navigate}>Analytics</AppShell>)
  await waitFor(() => expect(screen.getByRole('main')).toHaveFocus())
  expect(screen.getByRole('link', { name: 'Session history' })).toHaveAttribute('href', '#analysis-sessions')
  view.unmount()
  render(<AppShell mode="process">Monitoring</AppShell>)
  expect(screen.getByRole('button', { name: 'Expand sidebar' })).toBeInTheDocument()
})

it('renders one navigation and main landmark for embedded pages', () => {
  render(<AppShell mode="process"><PageLayout mode="process">Live capture</PageLayout></AppShell>)
  expect(screen.getAllByRole('navigation', { name: 'Main navigation' })).toHaveLength(1)
  expect(screen.getAllByRole('main')).toHaveLength(1)
  expect(screen.getByRole('link', { name: 'Skip to content' })).toHaveAttribute('href', '#main-content')
})

it('keeps theme switching usable when browser storage is blocked', async () => {
  const read = vi.spyOn(Storage.prototype, 'getItem').mockImplementation(() => { throw new Error('Storage blocked') })
  const write = vi.spyOn(Storage.prototype, 'setItem').mockImplementation(() => { throw new Error('Storage blocked') })
  try {
    render(<AppShell mode="process">Monitoring</AppShell>)
    await userEvent.click(screen.getByRole('button', { name: 'Switch to light theme' }))
    expect(document.documentElement).toHaveAttribute('data-theme', 'light')
    // Quota failures can reject writes while reads still succeed.
    read.mockRestore()
    await userEvent.click(screen.getByRole('button', { name: 'Switch to dark theme' }))
    expect(document.documentElement).toHaveAttribute('data-theme', 'dark')
  } finally { read.mockRestore(); write.mockRestore() }
})
