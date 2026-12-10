import { StatusBadge } from '../components/StatusBadge'
import { useCallback, useEffect, useState } from 'react'
import { CircleStop, Play, RefreshCw, Search } from 'lucide-react'
import type { MonitoringMode } from '../components/Sidebar'
import { PageLayout } from '../components/AppShell'
import { ReportProgress } from '../components/ReportProgress'
import { MonitoringWorkbench } from '../components/MonitoringWorkbench'
import { useSessionStream } from '../hooks/useSessionStream'
import { api, errorMessage, type ProcessInfo, type Session } from '../services/api'

export default function Dashboard({ onModeChange, onOpenReport, initialSession }: { onModeChange?: (mode: MonitoringMode) => void; onOpenReport?: (sessionId: string) => void; initialSession?: Session }) {
  const [processes, setProcesses] = useState<ProcessInfo[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [search, setSearch] = useState('')
  const [selected, setSelected] = useState('')
  const [interval, setIntervalSeconds] = useState(1)
  const [session, setSession] = useState<Session | undefined>(initialSession)
  useEffect(() => { if (initialSession) setSession(initialSession) }, [initialSession])
  const [busy, setBusy] = useState(false)
  const [history, setHistory] = useState<Session[]>([])
  const [historyTotal, setHistoryTotal] = useState(0)
  const [offset, setOffset] = useState(0)
  const [refreshToken, setRefreshToken] = useState(0)
  const [now, setNow] = useState(Date.now())
  const updateSession = useCallback((value: Session) => setSession(value), [])
  const { metrics, connection, streamError } = useSessionStream(session?.id, updateSession)

  const refreshProcesses = useCallback(async () => {
    setLoading(true)
    setError(null)
    setRefreshToken(value => value + 1)
    try { setProcesses(await api.processes()) }
    catch (cause) {
      setProcesses([])
      setSelected('')
      setError(errorMessage(cause))
    }
    finally { setLoading(false) }
  }, [])

  useEffect(() => { void refreshProcesses() }, [refreshProcesses])
  useEffect(() => {
    let disposed = false
    api.sessions(offset).then(page => {
      if (!disposed) { setHistory(page.items); setHistoryTotal(page.total) }
    }).catch(cause => { if (!disposed) setError(errorMessage(cause)) })
    return () => { disposed = true }
  }, [offset, session?.id, session?.state, refreshToken])
  useEffect(() => {
    const timer = window.setInterval(() => setNow(Date.now()), 1000)
    return () => window.clearInterval(timer)
  }, [])

  const key = (process: ProcessInfo) => `${process.pid}:${process.create_time}`
  const target = processes.find(process => key(process) === selected)
  const filtered = processes.filter(process =>
    `${process.name} ${process.pid} ${process.username ?? ''}`.toLowerCase().includes(search.toLowerCase()))
  const running = session?.state === 'running'
  const seconds = session ? Math.max(0, Math.floor((
    session.stopped_at ? Date.parse(session.stopped_at) : now
  ) - Date.parse(session.started_at)) / 1000) : 0

  async function start() {
    if (!target) return
    setBusy(true); setError(null)
    try { setSession(await api.start(target, interval)) }
    catch (cause) { setError(errorMessage(cause)) }
    finally { setBusy(false) }
  }
  async function stop() {
    if (!session) return
    setBusy(true); setError(null)
    try { setSession(await api.stop(session.id)) }
    catch (cause) { setError(errorMessage(cause)) }
    finally { setBusy(false) }
  }

  return <PageLayout mode="process" onModeChange={onModeChange}>
      <header className="flex flex-wrap items-center justify-between gap-4">
        <div><p className="eyebrow">APPLICATION PERFORMANCE</p><h1>Live monitoring</h1>
          <p className="muted mt-2">Select a process. Follow the evidence.</p></div>
        <span className="host-badge"><span className="status-dot" /> Backend host metrics</span>
      </header>

      {(error || streamError || session?.error) && <div role="alert" className="alert">
        {error || streamError || session?.error}
      </div>}

      {session && session.state !== 'running' && <ReportProgress mode="process" sessionId={session.id} onOpen={() => onOpenReport?.(session.id)} />}
      <section className="panel mt-7" aria-labelledby="target-heading" aria-busy={loading}>
        <details className="capture-setup" open={!session}><summary id="target-heading">Capture setup{session ? ` · ${session.process_name} · PID ${session.pid}` : ' · choose a target process'}</summary>
        <div className="flex items-center justify-between gap-3 mb-5 mt-3"><h2>Target process</h2>
          <button className="button-secondary" onClick={() => void refreshProcesses()} disabled={loading}>
            <RefreshCw size={15} className={loading ? 'is-spinning' : undefined} />{loading ? 'Loading…' : 'Refresh processes'}</button></div>
        <div className="process-controls">
          <div><label htmlFor="search">Search processes</label><div className="search-wrap">
            <Search size={16} /><input id="search" placeholder="Name, PID or user" value={search}
              onChange={event => setSearch(event.target.value)} /></div></div>
          <div><label htmlFor="process">Running process</label><select id="process" value={selected}
            disabled={loading || running || busy} onChange={event => setSelected(event.target.value)}>
            <option value="">{loading ? 'Loading processes…' : 'Select a process'}</option>
            {target && !filtered.includes(target) && <option value={key(target)}>{target.name} · PID {target.pid}</option>}
            {filtered.map(process => <option key={key(process)} value={key(process)}>
              {process.name} · PID {process.pid}{process.username ? ` · ${process.username}` : ''}
            </option>)}
          </select></div>
          <div><label htmlFor="interval">Interval (seconds)</label><input id="interval" type="number"
            min="0.2" max="60" step="0.1" value={interval} disabled={running || busy}
            onChange={event => setIntervalSeconds(Number(event.target.value))} /></div>
          <button className="button-primary" onClick={() => void start()}
            disabled={!target || running || busy || !Number.isFinite(interval) || interval < 0.2 || interval > 60}>
            <Play size={16} />Start monitoring</button>

        </div>
        {!loading && !filtered.length && <p className="muted mt-3">No accessible processes match this search.</p>}
        <p className="muted text-xs mt-4">CPU is primed before collection. The first sample arrives after one interval.</p></details>
        <div className="capture-toolbar"><span className="muted">{running ? 'Recording measured process telemetry' : session ? 'Saved capture · original measurements retained' : 'Ready for a new capture'}</span>
          <button className="button-secondary" onClick={() => void stop()} disabled={!running || busy}><CircleStop size={16} />Stop</button></div>
      </section>

      <section className="session-strip" aria-label="Session status">
        <div><span className="label">STATUS</span><strong role="status"><StatusBadge value={session?.state ?? 'Ready'} /></strong></div>
        <div><span className="label">PROCESS</span><strong>{session ? `${session.process_name} · ${session.pid}` : 'No target selected'}</strong></div>
        <div><span className="label">DURATION</span><strong>{Math.floor(seconds / 60)}m {Math.floor(seconds % 60)}s</strong></div>
        <div><span className="label">STREAM</span><strong><StatusBadge value={connection} /></strong></div>
      </section>

      <MonitoringWorkbench key={session?.id ?? 'ready'} metrics={metrics} scope={`process-${session?.id ?? 'ready'}`} />
      <p className="muted text-xs mt-3">{metrics.length ? `Latest sample: ${new Date(metrics.at(-1)!.timestamp).toLocaleString()} · Process status: ${metrics.at(-1)!.process_status}` : 'No samples collected yet.'}
        {' '}Charts retain the latest 300 samples; all samples persist in SQLite. Process CPU can exceed 100% across cores.</p>

      <section className="panel mt-7" id="sessions" aria-labelledby="history-heading">
        <div className="flex items-center justify-between mb-4 gap-3"><h2 id="history-heading">Session history</h2>
          <span className="muted text-sm">{historyTotal} sessions</span></div>
        {!history.length ? <p className="muted py-6">No sessions yet. Start monitoring a process to create one.</p> :
          <div tabIndex={0} className="overflow-x-auto"><table><thead><tr><th>Process / PID</th><th>Started</th><th>Interval</th><th>Status</th><th>Details</th></tr></thead>
            <tbody>{history.map(item => <tr key={item.id}>
              <td>{item.process_name}<span className="muted ml-2">{item.pid}</span></td>
              <td>{new Date(item.started_at).toLocaleString()}</td><td>{item.sample_interval_seconds}s</td>
              <td><StatusBadge value={item.state} /></td>
              <td><button className="text-button" disabled={busy || (running && item.id !== session?.id)}
                aria-label={`View ${item.process_name} session ${item.id}`} onClick={() => setSession(item)}>View</button></td>
            </tr>)}</tbody></table></div>}
        {historyTotal > 10 && <div className="flex gap-3 justify-end mt-4">
          <button className="button-secondary" disabled={offset === 0} onClick={() => setOffset(offset - 10)}>Previous</button>
          <button className="button-secondary" disabled={offset + 10 >= historyTotal} onClick={() => setOffset(offset + 10)}>Next</button>
        </div>}
      </section>
      <footer>AppMonitor AI · Measured process telemetry · Open Analytics after Stop to review recorded sessions.</footer>
  </PageLayout>
}
