declare global { interface Window { __APPMONITOR_DESKTOP__?: boolean } }

export const isDesktop = () => typeof window !== 'undefined' && window.__APPMONITOR_DESKTOP__ === true
const keys = ['appmonitor.theme', 'appmonitor.motion', 'appmonitor.sidebar', 'appmonitor.displayName']
let preferenceNotice = ''
let saves: Promise<unknown> = Promise.resolve()
export const flushDesktopPreferences = () => saves
const savedPreferences = new Map<string, string>()
export const savedDesktopPreference = (key: string) => isDesktop() ? savedPreferences.get(key) ?? null : null
export const desktopPreferenceNotice = () => preferenceNotice
function notice(value: string) {
  preferenceNotice = value
  window.dispatchEvent(new Event('appmonitor-desktop-preferences'))
}

export async function desktopRequest<T>(path: string, body?: object): Promise<T> {
  const response = await fetch('/api/desktop/' + path, {
    method: body === undefined ? 'GET' : 'POST', credentials: 'same-origin',
    headers: { 'Content-Type': 'application/json', 'X-AppMonitor-Desktop': '1' },
    ...(body === undefined ? {} : { body: JSON.stringify(body) }),
  })
  if (!response.ok) throw new Error(response.status === 403
    ? 'Reopen the dashboard from the AppMonitor window to use desktop controls.'
    : 'The desktop operation failed. Check the AppMonitor window and retry.')
  return response.json() as Promise<T>
}

export async function initializeDesktopPreferences() {
  if (!isDesktop()) return
  try {
    const values = await desktopRequest<Record<string, unknown>>('preferences')
    // The user-data file is authoritative even when a fallback port changes origin.
    for (const key of keys) {
      const value = values[key]
      if (typeof value === 'string' && value.length <= 40) savedPreferences.set(key, value)
      else savedPreferences.delete(key)
      try {
        localStorage.removeItem(key)
        if (savedPreferences.has(key)) localStorage.setItem(key, savedPreferences.get(key)!)
      } catch { /* The desktop file remains usable when browser storage is denied. */ }
    }
  } catch {
    notice('Persistent desktop preferences could not be loaded. Reopen from the AppMonitor window.')
  }
}

export function persistDesktopPreference(key: string, value: string) {
  if (!isDesktop() || !keys.includes(key)) return
  savedPreferences.set(key, value)
  saves = saves.then(() => desktopRequest('preferences', { key, value }))
    .then(() => notice(''))
    .catch(() => notice('Preferences are kept in this browser; saving to the desktop data folder failed.'))
}
