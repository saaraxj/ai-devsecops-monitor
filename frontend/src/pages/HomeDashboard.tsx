import { useState } from 'react'
import { Activity, ArrowDown, ArrowRight, ArrowUp, Clock3, Cpu, FileText, Globe, HardDrive, HeartPulse, MemoryStick, Pencil, RefreshCw, ScanLine, Sparkles } from 'lucide-react'
import { PageLayout } from '../components/AppShell'
import { HelpTip } from '../components/HelpTip'
import { StatusBadge } from '../components/StatusBadge'
import { HomeGauge, HomeSparkline } from '../components/HomeVisuals'
import type { MonitoringMode } from '../components/Sidebar'
import { useHomeOverview } from '../hooks/useHomeOverview'
import { ageSeconds, currentInsights, greeting, isFresh, performanceHealth, validPercent } from '../home/health'
import type { HomeFinding, HomeSession } from '../services/homeApi'
import type { ReportInfo } from '../services/reportApi'

const size = (bytes: number | null | undefined) => bytes == null ? 'Unavailable' : `${(bytes / 1024 ** 3).toLocaleString(undefined, { maximumFractionDigits: 1 })} GiB`
const rate = (bytes: number | null | undefined) => bytes == null ? '—' : (bytes / 1024).toLocaleString(undefined, { maximumFractionDigits: 1 })
const date = (stamp: string) => new Date(stamp).toLocaleString()
function nameFromStorage() { try { return localStorage.getItem('appmonitor.displayName')?.slice(0, 40) ?? '' } catch { return '' } }
export default function HomeDashboard({ onModeChange, onOpenSession, onOpenFinding, onOpenReport }: {
  onModeChange: (mode: MonitoringMode) => void
  onOpenSession: (item: HomeSession) => void
  onOpenFinding: (item: HomeFinding) => void
  onOpenReport: (item: ReportInfo) => void
}) {
  const { snapshot, series, activity, error, activityError, loading, refreshing, now, refresh } = useHomeOverview()
  const [name, setName] = useState(nameFromStorage)
  const [draftName, setDraftName] = useState(name)
  const [editingName, setEditingName] = useState(false)
  const [nameNotice, setNameNotice] = useState('')
  const [volume, setVolume] = useState('')
  const [activityTab, setActivityTab] = useState('all')
  const fresh = !error && isFresh(snapshot?.timestamp, now)
  const health = performanceHealth(snapshot, now, !!error)
  const insights = currentInsights(snapshot, now, !!error)
  const active: HomeSession[] = [
    ...(snapshot?.active_process_sessions.map(session => ({ mode: 'process' as const, session })) ?? []),
    ...(snapshot?.active_system_sessions.map(session => ({ mode: 'system' as const, session })) ?? []),
  ]
  const volumes = snapshot?.storage ?? []
  const selectedVolume = volumes.find(item => item.mountpoint === volume) ?? [...volumes].sort((a, b) => (b.used_percent ?? -1) - (a.used_percent ?? -1))[0]
  const recent = [
    ...(activity?.sessions.map(item => ({ kind: 'sessions', id: `${item.mode}:${item.session.id}`, stamp: item.session.stopped_at ?? item.session.started_at,
      title: item.mode === 'process' ? item.session.process_name : 'System & Network', detail: `${item.mode === 'process' ? 'Application' : 'System'} capture`, status: item.session.state, open: () => onOpenSession(item), label: `Open ${item.mode} session ${item.session.id}` })) ?? []),
    ...(activity?.findings.map(item => ({ kind: 'findings', id: item.anomaly.id, stamp: item.anomaly.timestamp,
      title: item.anomaly.kind.replaceAll('_', ' '), detail: `Historical finding · ${item.anomaly.method}`, status: item.anomaly.severity, open: () => onOpenFinding(item), label: `Review historical anomaly ${item.anomaly.id}` })) ?? []),
    ...(activity?.reports.map(item => ({ kind: 'reports', id: item.id, stamp: item.created_at,
      title: `${item.mode === 'process' ? 'Application' : 'System'} report · v${item.version}`, detail: 'Saved report', status: item.status, open: () => onOpenReport(item), label: `Open report ${item.id}` })) ?? []),
  ].filter(item => activityTab === 'all' || item.kind === activityTab).sort((a, b) => Date.parse(b.stamp) - Date.parse(a.stamp)).slice(0, 8)
  const actions = [
    { label: 'Monitor an application', detail: 'Choose a running process', mode: 'process', icon: Activity },
    { label: 'Monitor system and network', detail: 'Start a host-wide capture', mode: 'system', icon: Globe },
    { label: 'Investigate an issue', detail: 'Review evidence with AI', mode: 'investigation', icon: Sparkles },
    { label: 'View reports', detail: 'Explore saved PDF & CSV reports', mode: 'reports', icon: FileText },
  ] as const
  return <PageLayout mode="home" onModeChange={onModeChange}>
    <header className="home-header"><div><p className="eyebrow">{greeting(new Date(now).getHours(), name)}</p><h1>Your PC, at a glance</h1>
      <p className="muted mt-2">A clearer picture of your computer. One measured moment at a time.</p></div>
      <div className="home-header-actions"><button className="button-secondary" onClick={() => { setDraftName(name); setEditingName(!editingName) }}><Pencil size={13} />Personalize</button>
        <button className="icon-button" aria-label="Refresh Home" title="Refresh Home" disabled={refreshing} onClick={refresh}><RefreshCw size={16} className={refreshing ? 'is-spinning' : undefined} /></button></div>
    </header>
    {editingName && <form className="panel home-name-form mt-4" onSubmit={event => { event.preventDefault(); const value = draftName.trim(); setName(value); setEditingName(false); try { localStorage.setItem('appmonitor.displayName', value); setNameNotice('Name saved on this device.') } catch { setNameNotice('Name kept for this visit; browser storage is unavailable.') } }}>
      <div><label htmlFor="home-name">What should we call you? (optional)</label><input id="home-name" maxLength={40} value={draftName} onChange={event => setDraftName(event.target.value)} autoComplete="given-name" /></div><button className="button-primary" type="submit">Save name</button><button className="button-secondary" type="button" onClick={() => setEditingName(false)}>Cancel</button></form>}
    {nameNotice && <p className="muted text-xs mt-3">{nameNotice}</p>}
    <div className="home-freshness"><span role="status"><span className={`badge-dot ${fresh ? 'home-live-dot' : ''}`} />{loading ? 'Connecting to your backend…' : fresh ? 'Live snapshot' : error ? 'Connection unavailable' : 'Measurements are stale'}</span>
      <span>{snapshot ? `Measured ${Math.max(0, Math.floor(ageSeconds(snapshot.timestamp, now)))}s ago` : 'No snapshot yet'} · Backend computer · Read-only</span></div>
    {error && <div className="alert" role="alert">{error} Last measurements, if shown, are historical. The score and current insights are withheld.</div>}
    <div className="home-top-grid mt-5">
      <section className="panel home-health" aria-label="PC performance health">
        <div className="section-heading"><span className="home-card-icon"><HeartPulse size={19} /></span><HelpTip label="PC performance score">A deterministic estimate of CPU, RAM and storage headroom. It does not diagnose hardware, security, temperature or battery health.</HelpTip></div>
        <p className="eyebrow mt-5">PC PERFORMANCE SCORE</p><HomeGauge large value={health.score} label="PC performance score" />
        <h2>{health.classification}</h2><p className="muted text-xs mt-2">{health.score == null ? health.missing.length ? `Waiting for: ${health.missing.join(', ')}.` : 'A fresh connected snapshot is required.' : 'A utilization snapshot, not a diagnosis. Brief busy periods are normal.'}</p>
        <details className="home-score-details mt-5"><summary>How this score is calculated</summary>
          <p className="muted text-xs mt-2">Start at 100. CPU (40 points), RAM (40) and the most-used volume (20) lose points linearly above 60%, 70% and 80% usage respectively, reaching their full penalty at 100%. The total is rounded once.</p>
          <div className="overflow-x-auto mt-2"><table><thead><tr><th>Factor</th><th>Observed</th><th>Points lost</th></tr></thead><tbody>{health.factors.map(item => <tr key={item.label}><td>{item.label}</td><td>{item.value == null ? 'Unavailable' : `${item.value.toFixed(1)}%`}</td><td>{item.pointsLost?.toFixed(1) ?? '—'} / {item.weight}</td></tr>)}</tbody></table></div>
          <p className="muted text-xs mt-2">80–100: comfortable headroom · 50–79: under load · 0–49: high pressure. All three factors and all discovered volume percentages must be available. CPU/RAM must be ≤15s old and storage ≤45s. Network activity is not a penalty without a reliable link-capacity baseline.</p>
        </details>
      </section>
      <div className="home-metric-grid">
        <section className="panel home-metric" aria-label="Home CPU"><div className="section-heading"><h2><Cpu size={16} />CPU usage</h2><HelpTip label="Home CPU">Host-wide CPU utilization from two CPU-time snapshots. It ranges from 0 to 100%. A new or long-idle Home view first needs a second sample.</HelpTip></div>
          <div className="home-metric-body"><div><p className="home-metric-caption">{snapshot?.cpu_percent == null ? 'Collecting a valid interval' : fresh ? 'Current host load' : 'Last measured host load'}</p><button className="text-button" onClick={() => onModeChange('system')}>Explore CPU <ArrowRight size={12} /></button></div><HomeGauge value={validPercent(snapshot?.cpu_percent) ? snapshot.cpu_percent : null} label="Home CPU usage" /></div>
          <HomeSparkline samples={series} field="cpu_percent" /></section>
        <section className="panel home-metric" aria-label="Home RAM"><div className="section-heading"><h2><MemoryStick size={16} />Memory</h2><HelpTip label="Home RAM">Physical RAM used across the backend computer. It includes other applications and operating-system activity. High usage alone does not prove a memory leak.</HelpTip></div>
          <div className="home-metric-body"><div><p className="home-metric-caption">{size(snapshot?.ram_used_bytes)} / {size(snapshot?.ram_total_bytes)}</p><button className="text-button" onClick={() => onModeChange('system')}>Explore memory <ArrowRight size={12} /></button></div><HomeGauge value={validPercent(snapshot?.ram_percent) ? snapshot.ram_percent : null} label="Home RAM usage" /></div>
          <HomeSparkline samples={series} field="ram_percent" /></section>
        <section className="panel home-metric" aria-label="Home storage"><div className="section-heading"><h2><HardDrive size={16} />Storage capacity</h2><HelpTip label="Home storage">Capacity on mounted volumes, not disk activity. The score always uses the most-used discovered volume, even when you inspect a different one here. Volumes are not summed because mounts may share a device.</HelpTip></div>
          {selectedVolume ? <><select className="home-volume-select" aria-label="Storage volume" value={selectedVolume.mountpoint} onChange={event => setVolume(event.target.value)}>{volumes.map(item => <option key={item.mountpoint} value={item.mountpoint}>{item.mountpoint}</option>)}</select>
            <p className="home-storage-value">{size(selectedVolume.free_bytes)}<span> free</span></p><div className="performance-gauge" role="meter" aria-label="Storage capacity used" aria-valuemin={0} aria-valuemax={100} aria-valuenow={selectedVolume.used_percent ?? undefined} aria-valuetext={selectedVolume.used_percent == null ? 'Unavailable' : `${selectedVolume.used_percent.toFixed(1)}% used`}><span style={{ width: `${selectedVolume.used_percent ?? 0}%` }} /></div>
            <p className="muted text-xs">{selectedVolume.used_percent == null ? 'Usage unavailable' : `${selectedVolume.used_percent.toFixed(1)}% used`} · {size(selectedVolume.total_bytes)} total</p></> : <p className="empty-state">Storage capacity unavailable.</p>}
          <p className="home-card-footnote">{snapshot ? `Storage measured ${Math.max(0, Math.floor(ageSeconds(snapshot.storage_timestamp, now)))}s ago` : 'Waiting for mounted-volume measurements'}</p></section>
        <section className="panel home-metric" aria-label="Home network"><div className="section-heading"><h2><Globe size={16} />Network activity</h2><HelpTip label="Home network">Measured aggregate traffic across visible interfaces, including virtual adapters. Rates use actual elapsed time; they are not traffic attributed to one process or an internet-speed test.</HelpTip></div>
          <div className="home-network-values"><div><span><ArrowDown size={12} />Download</span><strong>{rate(snapshot?.download_bytes_per_second)}<small> KiB/s</small></strong></div><div><span><ArrowUp size={12} />Upload</span><strong>{rate(snapshot?.upload_bytes_per_second)}<small> KiB/s</small></strong></div></div>
          <HomeSparkline samples={series} field="download_bytes_per_second" secondField="upload_bytes_per_second" /><p className="home-card-footnote">Measured traffic, not a speed or connectivity test</p></section>
      </div>
    </div>
    <section className="home-quick-actions mt-5" aria-label="Quick actions">{actions.map(action => <button key={action.mode} onClick={() => onModeChange(action.mode)}><span className="home-action-icon"><action.icon size={19} /></span><span><strong>{action.label}</strong><small>{action.detail}</small></span><ArrowRight size={15} /></button>)}</section>
    <section className="panel mt-5" aria-label="Active monitoring sessions"><div className="section-heading"><h2><Activity size={16} />{fresh ? 'Active captures' : 'Last known active captures'} · {snapshot ? active.length : '—'}</h2><span className="subtle-badge">Opening Home does not record a capture</span></div>
      {!snapshot ? <p className="muted text-sm mt-4">Active captures are unavailable until the backend responds.</p> : !active.length ? <p className="muted text-sm mt-4">No active monitoring sessions in the latest snapshot. Use a quick action to start one.</p> : <div className="home-active-grid mt-4">{active.map(item => {
        const seconds = Math.max(0, Math.floor(((fresh ? now : Date.parse(snapshot.timestamp)) - Date.parse(item.session.started_at)) / 1000))
        return <button key={`${item.mode}:${item.session.id}`} className="home-active-item" aria-label={`Open active ${item.mode} session ${item.session.id}`} onClick={() => onOpenSession(item)}><span><strong>{item.mode === 'process' ? item.session.process_name : 'System & Network'}</strong><small><Clock3 size={11} />{Math.floor(seconds / 60)}m {seconds % 60}s · {item.session.sample_interval_seconds}s sampling</small></span><StatusBadge value={item.session.state} /><ArrowRight size={14} /></button>
      })}</div>}
    </section>
    <div className="home-lower-grid mt-5">
      <section className="panel" aria-label="Smart insights"><div className="section-heading"><div><p className="eyebrow">MAKE SENSE OF THE SIGNAL</p><h2><Sparkles size={16} />Smart insights</h2></div><span className="subtle-badge">Deterministic · No AI request</span></div>
        <p className="home-section-label mt-5">CURRENT OBSERVATIONS</p>
        {!insights.length ? <p className="muted text-sm mt-3">Current insights need fresh, available measurements. Missing data is never treated as zero.</p> : insights.map(insight => <article key={insight.title} className={`home-insight home-insight-${insight.tone}`}><span className="badge-dot" /><div><h3>{insight.title}</h3><p>{insight.text}</p></div></article>)}
        <p className="home-section-label mt-5">HISTORICAL FINDINGS</p>
        {activity?.findings.length ? activity.findings.slice(0, 2).map(item => <button className="home-historical-insight" key={item.anomaly.id} onClick={() => onOpenFinding(item)}><ScanLine size={15} /><span><strong>{item.anomaly.kind.replaceAll('_', ' ')}</strong><small>{date(item.anomaly.timestamp)} · {item.mode} · {item.anomaly.method}</small><span>{item.anomaly.explanation}</span><small>This stored finding does not establish a current problem.</small></span><ArrowRight size={14} /></button>) : <p className="muted text-sm mt-3">{activity ? 'No historical findings in the checked captures. This is not an all-clear for the computer.' : 'Loading historical findings…'}</p>}
        {activity && <p className="home-card-footnote">Checked the first 100 findings from each of {activity.checkedCaptures} recent completed captures. Full history is in Anomalies.</p>}
        {!!snapshot?.warnings.length && <details className="mt-4"><summary>Measurement availability · {snapshot.warnings.length} notices</summary><ul className="muted text-xs list-disc pl-5 mt-2">{snapshot.warnings.map(note => <li key={note}>{note}</li>)}</ul></details>}
      </section>
      <section className="panel" id="home-activity" aria-label="Recent activity"><div className="section-heading"><div><p className="eyebrow">PICK UP WHERE YOU LEFT OFF</p><h2>Recent activity</h2></div><Clock3 size={17} className="muted" /></div>
        <div className="home-activity-tabs" role="group" aria-label="Activity filter">{['all', 'sessions', 'findings', 'reports'].map(tab => <button className="chip-button" key={tab} aria-label={tab === 'all' ? 'Show all recent activity' : `Show recent ${tab}`} aria-pressed={activityTab === tab} onClick={() => setActivityTab(tab)}>{tab[0].toUpperCase() + tab.slice(1)}</button>)}</div>
        {activityError && <p className="alert">{activityError} Activity is unavailable.</p>}
        {!!activity?.notices.length && <div className="alert">{activity.notices.map(note => <p key={note}>{note}</p>)}</div>}
        {!activity ? <p className="empty-state">Loading recent activity…</p> : !recent.length ? <p className="empty-state">No {activityTab === 'all' ? 'activity' : activityTab} in this recent window yet. Saved captures and reports will appear here.</p> : <div className="home-activity-list">{recent.map(item => <button className="home-activity-row" key={`${item.kind}:${item.id}`} aria-label={item.label} onClick={item.open}><span className="home-event-icon">{item.kind === 'reports' ? <FileText size={16} /> : item.kind === 'findings' ? <ScanLine size={16} /> : <Activity size={16} />}</span><span><strong>{item.title}</strong><small>{item.detail} · {date(item.stamp)}</small><StatusBadge value={item.status} /></span><ArrowRight size={13} /></button>)}</div>}
        <p className="home-card-footnote">Recent window: 10 capture starts and 25 reports per monitoring mode. Refreshes every 30s while visible.{activity ? ` Last loaded ${date(activity.loadedAt)}.` : ''}</p>
      </section>
    </div>
    <footer>AppMonitor AI · Metrics describe the backend computer. Live snapshots are transient and are not saved as monitoring sessions. Performance headroom is not a hardware or security assessment.</footer>
  </PageLayout>
}
