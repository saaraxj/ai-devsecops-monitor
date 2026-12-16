import { useEffect, useState } from 'react'
import { version } from '../../package.json'
import { Moon, Sun, Monitor, Palette, Pencil } from 'lucide-react'
import { usePreferences } from '../ui/preferences'
import type { MonitoringMode } from '../components/Sidebar'
import { PageLayout } from '../components/AppShell'
import { analyticsError } from '../services/analyticsApi'
import { investigationApi, type AgentAvailability } from '../services/investigationApi'
import { reportApi, type ReportAvailability } from '../services/reportApi'
import { DesktopControls } from '../components/DesktopControls'
import { isDesktop } from '../services/desktopApi'

export default function SettingsDashboard({ onModeChange }: { onModeChange?: (mode: MonitoringMode) => void }) {
  const { theme, setTheme, motion, setMotion, displayName, setDisplayName } = usePreferences()
  const [draftName, setDraftName] = useState(displayName)
  const [editingName, setEditingName] = useState(false)
  const [nameNotice, setNameNotice] = useState('')
  const [agent, setAgent] = useState<AgentAvailability>()
  const [reports, setReports] = useState<ReportAvailability>()
  const [error, setError] = useState<string | null>(null)
  const [refresh, setRefresh] = useState(0)
  const [loading, setLoading] = useState(true)
  useEffect(() => {
    let disposed = false
    setLoading(true); setError(null)
    Promise.all([investigationApi.status(), reportApi.status()]).then(([ai, reporting]) => {
      if (!disposed) { setAgent(ai); setReports(reporting) }
    }).catch(cause => { if (!disposed) setError(analyticsError(cause)) })
      .finally(() => { if (!disposed) setLoading(false) })
    return () => { disposed = true }
  }, [refresh])
  return <PageLayout mode="settings" onModeChange={onModeChange}><p id="configuration" className="eyebrow">LOCAL OPERATOR CONFIGURATION</p><h1>Settings</h1>
      <p className="muted mt-2">Make the workspace yours. Review backend capabilities and reporting preferences.</p>
      <p className="muted text-xs mt-2">AppMonitor AI v{version}</p>
      <section className="panel appearance-panel mt-7" aria-labelledby="appearance-heading">
        <div className="section-heading"><div><p className="eyebrow">PERSONALIZE</p><h2 id="appearance-heading"><Palette size={18} /> Appearance</h2></div><span className="subtle-badge">Saved on this device</span></div>
        <p className="muted text-sm mt-2">Choose a theme that works for your environment.</p>
        <div className="theme-options" role="group" aria-label="Color theme">
          {([{ value: 'light', label: 'Light', icon: Sun }, { value: 'dark', label: 'Dark', icon: Moon }, { value: 'system', label: 'System', icon: Monitor }] as const).map(option =>
            <button key={option.value} className={`theme-option theme-preview-${option.value}`} aria-pressed={theme === option.value}
              onClick={() => setTheme(option.value)}><span className="theme-miniature" aria-hidden="true"><i /><span><b /><b /><b /></span></span>
              <span><option.icon size={16} />{option.label}<i className="selection-dot" /></span></button>)}
        </div>
        <label className="motion-preference"><span><strong>Interface animations</strong><small>Subtle counter and hover transitions. Your system’s reduced-motion preference always takes priority.</small></span>
          <input type="checkbox" aria-label="Interface animations" checked={motion} onChange={event => setMotion(event.target.checked)} /></label>
      </section>
      <section className="panel mt-5" aria-labelledby="dashboard-personalization-heading">
        <div className="section-heading"><div><p className="eyebrow">MAKE HOME YOURS</p><h2 id="dashboard-personalization-heading">Dashboard Personalization</h2></div>
          <button className="button-secondary" aria-expanded={editingName} aria-controls="dashboard-personalization-form" onClick={() => { setDraftName(displayName); setEditingName(!editingName); setNameNotice('') }}><Pencil size={13} />Personalize</button></div>
        <p className="muted text-sm mt-2">Choose an optional name for the greeting on Home. Saved on this device.</p>
        <p className="text-sm mt-3">Greeting name: <strong>{displayName || 'No name set'}</strong></p>
        {editingName && <form id="dashboard-personalization-form" className="dashboard-name-form mt-4" onSubmit={event => {
          event.preventDefault()
          const persisted = setDisplayName(draftName)
          setEditingName(false)
          setNameNotice(persisted ? 'Name saved on this device.' : 'Name kept for this visit; browser storage is unavailable.')
        }}>
          <div><label htmlFor="dashboard-name">What should we call you? (optional)</label><input id="dashboard-name" maxLength={40} value={draftName} onChange={event => setDraftName(event.target.value)} autoComplete="given-name" /></div>
          <button className="button-primary" type="submit">Save name</button><button className="button-secondary" type="button" onClick={() => setEditingName(false)}>Cancel</button>
        </form>}
        {nameNotice && <p role="status" className="muted text-xs mt-3">{nameNotice}</p>}
      </section>
      {error && <div className="alert" role="alert">{error}</div>}
      <button className="button-secondary mt-5" onClick={() => setRefresh(value => value + 1)} disabled={loading}>Refresh configuration</button>
      {loading && <p role="status" className="muted mt-4">Loading configuration…</p>}
      {agent && <section className="panel mt-5" aria-label="AI configuration"><h2>AI investigation</h2>
        <p className="text-sm mt-3">{agent.configured ? 'Backend key configured; a live connection is verified only by an actual investigation.' : 'AI unavailable until a backend Gemini key is configured.'}</p>
        {agent.reason && <p className="muted text-sm mt-2">{agent.reason}</p>}
        <div tabIndex={0} className="overflow-x-auto mt-3"><table><tbody>
          <tr><th>Configured model</th><td>{agent.model}</td></tr>
          <tr><th>Investigation limits</th><td>{agent.limits.rounds} rounds · {agent.limits.tool_calls} tool calls · {agent.limits.seconds}s</td></tr>
          <tr><th>Authorized log aliases</th><td>{agent.capabilities.logs.join(', ') || 'None'}</td></tr>
          <tr><th>Authorized source aliases</th><td>{agent.capabilities.projects.join(', ') || 'None'}</td></tr>
          <tr><th>Bandit / Semgrep</th><td>{agent.capabilities.bandit_available ? 'Available' : 'Unavailable'} / {agent.capabilities.semgrep_available ? 'Available' : 'Unavailable'}</td></tr>
        </tbody></table></div>
        <p className="muted text-sm mt-4">{isDesktop() ? 'Credentials stay in Windows user-bound encrypted storage. Configure Gemini through the native AppMonitor dialog.' : 'Credentials stay in backend/.env.'} The browser never edits or receives API keys. New investigations send bounded, redacted authorized evidence to Gemini and may consume provider quota.</p>
      </section>}
      {reports && <section className="panel mt-5" aria-label="Report configuration"><h2>Automatic reports</h2>
        <p className="text-sm mt-3">After Stop: {reports.automatic ? 'enabled' : 'disabled'}. Reports reuse saved AI findings; they never request Gemini.</p>
        <p className="muted text-sm mt-3">Analytics wait: {reports.analysis_wait_seconds}s · Investigation wait: {reports.investigation_wait_seconds}s. Reports use saved evidence and stay available when AI or ML is unavailable.</p>
        {reports.reason && <p className="muted text-sm mt-3">{reports.reason}</p>}
        <p className="muted text-sm mt-3">Reports never approve actions. Review proposals in AI Investigation. Regenerate a report to include later investigation or approval findings; old versions stay unchanged.</p>
      </section>}
      <DesktopControls />
      <section className="panel mt-5"><h2>Measurement scope and local setup</h2>
        <p className="text-sm mt-3">Measurements describe the computer running FastAPI. Process CPU is percent of one logical CPU and can exceed 100%. Network and disk totals describe the whole host; they are not attributed to an application.</p>
        <p className="muted text-sm mt-3">{isDesktop() ? 'Use the AppMonitor window for secure Gemini configuration. Advanced desktop settings take effect after restarting the application.' : 'Restart the backend after changing backend/.env. Use README and docs/DEMO_GUIDE.md for setup, source allowlists and Windows acceptance steps.'} Virtual memory, function timings and application HTTP latency are not collected by this monitor; missing optional counters remain unavailable.</p>
      </section>
  </PageLayout>
}
