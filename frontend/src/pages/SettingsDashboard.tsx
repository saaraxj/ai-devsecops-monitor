import { useEffect, useState } from 'react'
import { Sidebar, type MonitoringMode } from '../components/Sidebar'
import { analyticsError } from '../services/analyticsApi'
import { investigationApi, type AgentAvailability } from '../services/investigationApi'
import { reportApi, type ReportAvailability } from '../services/reportApi'

export default function SettingsDashboard({ onModeChange }: { onModeChange?: (mode: MonitoringMode) => void }) {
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
  return <div className="app-shell"><Sidebar mode="settings" onModeChange={onModeChange} />
    <main id="configuration"><p className="eyebrow">LOCAL OPERATOR CONFIGURATION</p><h1>Settings</h1>
      <p className="muted mt-2">Read-only configuration. Monitoring and saved reports remain usable without AI.</p>
      {error && <div className="alert" role="alert">{error}</div>}
      <button className="button-secondary mt-5" onClick={() => setRefresh(value => value + 1)} disabled={loading}>Refresh configuration</button>
      {loading && <p role="status" className="muted mt-4">Loading configuration…</p>}
      {agent && <section className="panel mt-5" aria-label="AI configuration"><h2>AI investigation</h2>
        <p className="text-sm mt-3">{agent.configured ? 'Backend key configured; a live connection is verified only by an actual investigation.' : 'AI unavailable until a backend Gemini key is configured.'}</p>
        {agent.reason && <p className="muted text-sm mt-2">{agent.reason}</p>}
        <div className="overflow-x-auto mt-3"><table><tbody>
          <tr><th>Configured model</th><td>{agent.model}</td></tr>
          <tr><th>Investigation limits</th><td>{agent.limits.rounds} rounds · {agent.limits.tool_calls} tool calls · {agent.limits.seconds}s</td></tr>
          <tr><th>Authorized log aliases</th><td>{agent.capabilities.logs.join(', ') || 'None'}</td></tr>
          <tr><th>Authorized source aliases</th><td>{agent.capabilities.projects.join(', ') || 'None'}</td></tr>
          <tr><th>Bandit / Semgrep</th><td>{agent.capabilities.bandit_available ? 'Available' : 'Unavailable'} / {agent.capabilities.semgrep_available ? 'Available' : 'Unavailable'}</td></tr>
        </tbody></table></div>
        <p className="muted text-sm mt-4">Credentials stay in backend/.env. The browser never edits or receives API keys. New investigations send bounded, redacted authorized evidence to Gemini and may consume provider quota.</p>
      </section>}
      {reports && <section className="panel mt-5" aria-label="Report configuration"><h2>Automatic reports</h2>
        <p className="text-sm mt-3">After Stop: {reports.automatic ? 'enabled' : 'disabled'} · New AI investigations for reports: {reports.new_ai_investigations ? 'allowed when configured' : 'disabled'}.</p>
        <p className="muted text-sm mt-3">Analytics wait: {reports.analysis_wait_seconds}s · Investigation wait: {reports.investigation_wait_seconds}s. Reports use saved evidence and stay available when AI or ML is unavailable.</p>
        {reports.reason && <p className="muted text-sm mt-3">{reports.reason}</p>}
        <p className="muted text-sm mt-3">Reports never approve actions. Review proposals in AI Investigation. Regenerate a report to include later investigation or approval findings; old versions stay unchanged.</p>
      </section>}
      <section className="panel mt-5"><h2>Measurement scope and local setup</h2>
        <p className="text-sm mt-3">Measurements describe the computer running FastAPI. Process CPU is percent of one logical CPU and can exceed 100%. Network and disk totals describe the whole host; they are not attributed to an application.</p>
        <p className="muted text-sm mt-3">Restart the backend after changing backend/.env. Use README and docs/DEMO_GUIDE.md for setup, source allowlists and Windows acceptance steps. Virtual memory, function timings and application HTTP latency are not collected by this monitor; missing optional counters remain unavailable.</p>
      </section>
    </main>
  </div>
}
