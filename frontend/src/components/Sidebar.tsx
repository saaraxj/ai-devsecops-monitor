import { Activity, Globe, ShieldCheck } from 'lucide-react'

export type MonitoringMode = 'process' | 'system'

export function Sidebar({ mode, onModeChange }: {
  mode: MonitoringMode; onModeChange?: (mode: MonitoringMode) => void
}) {
  return <aside className="sidebar">
    <a className="brand" href="/" aria-label="AppMonitor AI home"><Activity size={25} />
      <span>AppMonitor<span className="brand-ai"> AI</span></span></a>
    <p className="sidebar-caption">MONITORING MODES</p>
    <button className={mode === 'process' ? 'nav-active' : 'nav-link'}
      aria-pressed={mode === 'process'} onClick={() => onModeChange?.('process')}>
      <Activity size={18} /> Application Monitoring</button>
    <button className={mode === 'system' ? 'nav-active' : 'nav-link'}
      aria-pressed={mode === 'system'} onClick={() => onModeChange?.('system')}>
      <Globe size={18} /> System &amp; Network Monitoring</button>
    <a href={mode === 'process' ? '#sessions' : '#system-sessions'} className="nav-link">Session history</a>
    <div className="sidebar-note"><ShieldCheck size={20} /><p>Backend host telemetry</p>
      <span>Real measurements collected locally with psutil.</span></div>
  </aside>
}
