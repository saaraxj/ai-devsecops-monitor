import { useId } from 'react'
import { AudioLines, ChevronLeft, ChevronRight, History, ShieldCheck } from 'lucide-react'
import { navigation } from '../ui/navigation'

export type MonitoringMode = 'home' | 'process' | 'system' | 'analytics' | 'anomalies' | 'investigation' | 'reports' | 'settings' | 'devsecops'

export function Sidebar({ mode, onModeChange, collapsed = false, onToggle, onHistory }: {
  mode: MonitoringMode; onModeChange?: (mode: MonitoringMode) => void
  collapsed?: boolean; onToggle?: () => void; onHistory?: () => void
}) {
  const navigationId = useId()
  const historyTarget = mode === 'devsecops' ? '#security-history' : mode === 'home' ? '#home-activity' : mode === 'process' ? '#sessions' : mode === 'system' ? '#system-sessions' : mode === 'reports' ? '#report-history' : mode === 'investigation' ? '#investigation-history' : mode === 'settings' ? '#configuration' : '#analysis-sessions'
  return <aside className="sidebar" aria-label="Application sidebar">
    <div className="brand-row">
      <a className="brand" href="/" aria-label="AppMonitor AI home" onClick={event => {
        if (onModeChange) { event.preventDefault(); onModeChange('home') }
      }}><span className="brand-mark"><AudioLines size={23} /></span>
        <span className="brand-label">AppMonitor<span className="brand-ai">AI</span><small>OBSERVABILITY WORKSPACE</small></span></a>
      {onToggle && <button className="icon-button collapse-button" onClick={onToggle}
        aria-label={collapsed ? 'Expand sidebar' : 'Collapse sidebar'} aria-expanded={!collapsed} aria-controls={navigationId}>
        {collapsed ? <ChevronRight size={16} /> : <ChevronLeft size={16} />}</button>}
    </div>
    <nav id={navigationId} aria-label="Main navigation">
      {navigation.map(item => <div key={item.mode}>
        {'group' in item && <p className="sidebar-caption">{item.group}</p>}
        <button className={mode === item.mode ? 'nav-active' : 'nav-link'}
          aria-label={item.label} aria-pressed={mode === item.mode} aria-current={mode === item.mode ? 'page' : undefined}
          title={collapsed ? item.label : undefined} onClick={() => onModeChange?.(item.mode)}>
          <item.icon size={19} strokeWidth={1.7} /><span className="nav-label">{item.label}</span>
          {mode === item.mode && <span className="nav-indicator" aria-hidden="true" />}</button>
      </div>)}
      <a href={historyTarget} className="nav-link history-link" aria-label="Session history" title={collapsed ? 'Session history' : undefined} onClick={onHistory}>
        <History size={19} strokeWidth={1.7} /><span className="nav-label">Session history</span></a>
    </nav>
    <div className="sidebar-note"><ShieldCheck size={20} /><div><p>Evidence comes first.</p>
      <span>Real telemetry. Clear decisions.</span></div></div>
    <div className="sidebar-host"><span className="host-glyph">L</span><div className="nav-label"><strong>Local workspace</strong><span>Backend host telemetry</span></div></div>
  </aside>
}
