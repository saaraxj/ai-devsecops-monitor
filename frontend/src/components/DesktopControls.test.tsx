import { act, fireEvent, render, renderHook, screen, waitFor } from '@testing-library/react'
import { afterEach, expect, test, vi } from 'vitest'
import { DesktopControls } from './DesktopControls'
import { initializeDesktopPreferences, persistDesktopPreference } from '../services/desktopApi'
import { usePreferences } from '../ui/preferences'

afterEach(() => {
  delete window.__APPMONITOR_DESKTOP__
  vi.unstubAllGlobals()
  vi.restoreAllMocks()
})

test('development mode makes no desktop requests or UI changes', () => {
  const fetcher = vi.fn()
  vi.stubGlobal('fetch', fetcher)
  const view = render(<DesktopControls />)
  expect(view.container).toBeEmptyDOMElement()
  expect(fetcher).not.toHaveBeenCalled()
})

test('configuration requests the native dialog and never collects a key in React', async () => {
  window.__APPMONITOR_DESKTOP__ = true
  const fetcher = vi.fn().mockResolvedValueOnce({ ok: true, json: async () => ({ native_configuration: true, credential_notice: null }) })
    .mockResolvedValue({ ok: true, json: async () => ({ message: 'Enter the key only in the native AppMonitor dialog' }) })
  vi.stubGlobal('fetch', fetcher)
  const view = render(<DesktopControls />)
  const button = await screen.findByRole('button', { name: 'Configure Gemini securely' })
  await waitFor(() => expect(button).toBeEnabled())
  fireEvent.click(button)
  expect(await screen.findByText('Enter the key only in the native AppMonitor dialog')).toBeVisible()
  expect(fetcher.mock.calls.at(-1)).toEqual(['/api/desktop/configure', expect.objectContaining({ method: 'POST', body: '{}', credentials: 'same-origin' })])
  expect(view.container.querySelector('input')).toBeNull()
})

test('desktop preferences load before mount and persist only approved keys', async () => {
  window.__APPMONITOR_DESKTOP__ = true
  localStorage.setItem('appmonitor.displayName', 'stale browser value')
  const fetcher = vi.fn().mockResolvedValue({ ok: true, json: async () => ({ 'appmonitor.theme': 'dark', 'appmonitor.displayName': 'Saved user' }) })
  vi.stubGlobal('fetch', fetcher)
  await initializeDesktopPreferences()
  expect(localStorage.getItem('appmonitor.displayName')).toBe('Saved user')
  persistDesktopPreference('api_key', 'must never be sent')
  persistDesktopPreference('appmonitor.theme', 'light')
  await waitFor(() => expect(fetcher).toHaveBeenCalledTimes(2))
  expect(JSON.parse(fetcher.mock.calls[1][1].body)).toEqual({ key: 'appmonitor.theme', value: 'light' })
})

test('shutdown needs explicit confirmation and reports failures without response bodies', async () => {
  window.__APPMONITOR_DESKTOP__ = true
  vi.spyOn(window, 'confirm').mockReturnValue(true)
  const fetcher = vi.fn().mockResolvedValueOnce({ ok: true, json: async () => ({ native_configuration: false }) })
    .mockResolvedValue({ ok: false, status: 403 })
  vi.stubGlobal('fetch', fetcher)
  render(<DesktopControls />)
  fireEvent.click(screen.getByRole('button', { name: 'Exit AppMonitor' }))
  expect(await screen.findByText('Reopen the dashboard from the AppMonitor window to use desktop controls.')).toBeVisible()
  expect(window.confirm).toHaveBeenCalledOnce()
})

test('persistent desktop preferences remain usable when browser storage is denied', async () => {
  window.__APPMONITOR_DESKTOP__ = true
  const fetcher = vi.fn().mockResolvedValue({ ok: true, json: async () => ({ 'appmonitor.displayName': 'Desktop saved name', 'appmonitor.theme': 'dark' }) })
  vi.stubGlobal('fetch', fetcher)
  vi.spyOn(Storage.prototype, 'getItem').mockImplementation(() => { throw new DOMException('denied', 'SecurityError') })
  vi.spyOn(Storage.prototype, 'setItem').mockImplementation(() => { throw new DOMException('denied', 'SecurityError') })
  await initializeDesktopPreferences()
  const { result } = renderHook(() => usePreferences())
  expect(result.current.displayName).toBe('Desktop saved name')
  act(() => { result.current.setTheme('light') })
  expect(result.current.theme).toBe('light')
  await waitFor(() => expect(fetcher).toHaveBeenCalledTimes(2))
  expect(JSON.parse(fetcher.mock.calls[1][1].body)).toEqual({ key: 'appmonitor.theme', value: 'light' })
})
