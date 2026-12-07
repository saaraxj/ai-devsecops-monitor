import { useSyncExternalStore } from 'react'

export type ThemePreference = 'dark' | 'light' | 'system'
const CHANGE = 'appmonitor-preferences'
const fallbackStorage = new Map<string, string>()
function read(key: string) {
  if (fallbackStorage.has(key)) return fallbackStorage.get(key)!
  try { return localStorage.getItem(key) } catch { return null }
}
function write(key: string, value: string) {
  try { localStorage.setItem(key, value); fallbackStorage.delete(key) } catch { fallbackStorage.set(key, value) }
  window.dispatchEvent(new Event(CHANGE))
}
function subscribe(listener: () => void) {
  window.addEventListener('storage', listener)
  window.addEventListener(CHANGE, listener)
  return () => { window.removeEventListener('storage', listener); window.removeEventListener(CHANGE, listener) }
}
function subscribeColorScheme(listener: () => void) {
  const media = window.matchMedia?.('(prefers-color-scheme: dark)')
  media?.addEventListener('change', listener)
  return () => media?.removeEventListener('change', listener)
}
export function usePreferences() {
  const theme = useSyncExternalStore(subscribe, () => {
    const stored = read('appmonitor.theme')
    return stored === 'light' || stored === 'dark' ? stored : 'system'
  })
  const systemDark = useSyncExternalStore(subscribeColorScheme,
    () => window.matchMedia?.('(prefers-color-scheme: dark)').matches ?? true)
  const motion = useSyncExternalStore(subscribe, () => read('appmonitor.motion') !== 'reduced')
  const collapsed = useSyncExternalStore(subscribe, () => read('appmonitor.sidebar') === 'collapsed')
  return {
    theme, resolvedTheme: theme === 'system' ? systemDark ? 'dark' : 'light' : theme,
    setTheme: (value: ThemePreference) => write('appmonitor.theme', value),
    motion, setMotion: (value: boolean) => write('appmonitor.motion', value ? 'system' : 'reduced'),
    collapsed, setCollapsed: (value: boolean) => write('appmonitor.sidebar', value ? 'collapsed' : 'expanded'),
  }
}
