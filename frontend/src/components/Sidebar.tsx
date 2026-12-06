import { Activity, Globe, ShieldCheck } from 'lucide-react'

export type MonitoringMode = 'process' | 'system' | 'analytics' | 'anomalies' | 'investigation' | 'reports' | 'settings'

export function Sidebar({ mode, onModeChange }: {
  mode: MonitoringMode; onModeChange?: (mode: MonitoringMode) => void
}) {
  return <aside className="sidebar">
    <a className="brand" href="/" aria-label="AppMonitor AI home" onClick={event => {
      if (onModeChange) { event.preventDefault(); onModeChange('process') }
    }}><Activity size={25} />
      <span>AppMonitor<span className="brand-ai"> AI</span></span></a>
    <p className="sidebar-caption">MONITORING MODES</p>
    <button className={mode === 'process' ? 'nav-active' : 'nav-link'}
      aria-pressed={mode === 'process'} onClick={() => onModeChange?.('process')}>
      <Activity size={18} /> Application Monitoring</button>
    <button className={mode === 'system' ? 'nav-active' : 'nav-link'}
      aria-pressed={mode === 'system'} onClick={() => onModeChange?.('system')}>
      <Globe size={18} /> System &amp; Network Monitoring</button>
    <a href={mode === 'process' ? '#sessions' : mode === 'system' ? '#system-sessions' : mode === 'reports' ? '#report-history' : mode === 'investigation' ? '#investigation-history' : mode === 'settings' ? '#configuration' : '#analysis-sessions'} className="nav-link">Session history</a>
    <button className={mode === 'analytics' ? 'nav-active' : 'nav-link'} aria-pressed={mode === 'analytics'} onClick={() => onModeChange?.('analytics')}>Analytics</button>
    <button className={mode === 'anomalies' ? 'nav-active' : 'nav-link'} aria-pressed={mode === 'anomalies'} onClick={() => onModeChange?.('anomalies')}>Anomalies</button>
    <button className={mode === 'investigation' ? 'nav-active' : 'nav-link'} aria-pressed={mode === 'investigation'} onClick={() => onModeChange?.('investigation')}>AI Investigation</button>
    <button className={mode === 'reports' ? 'nav-active' : 'nav-link'} aria-pressed={mode === 'reports'} onClick={() => onModeChange?.('reports')}>Reports</button>
    <button className={mode === 'settings' ? 'nav-active' : 'nav-link'} aria-pressed={mode === 'settings'} onClick={() => onModeChange?.('settings')}>Settings</button>
    <div className="sidebar-note"><ShieldCheck size={20} /><p>Backend host telemetry</p>
      <span>Real measurements collected locally with psutil.</span></div>
  </aside>
}
