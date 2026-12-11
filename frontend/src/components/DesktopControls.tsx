import { useEffect, useState } from 'react'
import { desktopPreferenceNotice, desktopRequest, flushDesktopPreferences, isDesktop } from '../services/desktopApi'

interface DesktopStatus { native_configuration: boolean; credential_notice: string | null }

export function DesktopControls() {
  const [status, setStatus] = useState<DesktopStatus>()
  const [message, setMessage] = useState('')
  const [preference, setPreference] = useState(desktopPreferenceNotice)
  useEffect(() => {
    if (!isDesktop()) return
    let disposed = false
    desktopRequest<DesktopStatus>('status').then(value => { if (!disposed) setStatus(value) })
      .catch(() => { if (!disposed) setMessage('Desktop status is unavailable.') })
    const update = () => setPreference(desktopPreferenceNotice())
    window.addEventListener('appmonitor-desktop-preferences', update)
    return () => { disposed = true; window.removeEventListener('appmonitor-desktop-preferences', update) }
  }, [])
  if (!isDesktop()) return null
  async function control(path: 'configure' | 'shutdown') {
    if (path === 'shutdown' && !window.confirm('Stop AppMonitor and finish background work?')) return
    try {
      if (path === 'shutdown') await flushDesktopPreferences()
      const result = await desktopRequest<{ message: string }>(path, {})
      setMessage(result.message)
    } catch (cause) { setMessage(cause instanceof Error ? cause.message : 'Desktop operation failed.') }
  }
  return <section className="panel mt-5" aria-label="Desktop application">
    <h2>Desktop application</h2>
    <p className="muted text-sm mt-3">The AppMonitor window controls this local instance. Gemini keys are entered only in a masked native Windows dialog and encrypted for your signed-in Windows user. They never pass through this page.</p>
    {status?.credential_notice && <p className="alert mt-3">{status.credential_notice}</p>}
    {preference && <p role="alert" className="alert mt-3">{preference}</p>}
    <div className="flex flex-wrap gap-3 mt-4">
      <button className="button-secondary" disabled={!status?.native_configuration} onClick={() => void control('configure')}>Configure Gemini securely</button>
      <button className="button-secondary" onClick={() => void control('shutdown')}>Exit AppMonitor</button>
    </div>
    {message && <p role="status" className="muted mt-3">{message}</p>}
  </section>
}
