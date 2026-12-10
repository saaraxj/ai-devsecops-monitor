import { StatusBadge } from '../components/StatusBadge'
import { useCallback, useEffect, useState } from 'react'
import { CircleStop, Play, RefreshCw } from 'lucide-react'
import type { MonitoringMode } from '../components/Sidebar'
import { PageLayout } from '../components/AppShell'
import { ReportProgress } from '../components/ReportProgress'
import { MetricChart } from '../components/MetricChart'
import { useSessionStream } from '../hooks/useSessionStream'
import { errorMessage } from '../services/api'
import { systemApi, type SystemInfo, type SystemMetric, type SystemSession } from '../services/systemApi'

const value = (number: number | null | undefined, divisor = 1) => number == null
  ? 'Unavailable' : (number / divisor).toLocaleString(undefined, { maximumFractionDigits: 1 })

export default function SystemDashboard({ onModeChange, onOpenReport, initialSession }: { onModeChange?: (mode: MonitoringMode) => void; onOpenReport?: (sessionId: string) => void; initialSession?: SystemSession }) {
  const [info, setInfo] = useState<SystemInfo>()
  const [session, setSession] = useState<SystemSession | undefined>(initialSession)
  useEffect(() => { if (initialSession) setSession(initialSession) }, [initialSession])
  const [history, setHistory] = useState<SystemSession[]>([])
  const [total, setTotal] = useState(0)
  const [offset, setOffset] = useState(0)
  const [interval, setIntervalSeconds] = useState(1)
  const [loading, setLoading] = useState(true)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [refreshToken, setRefreshToken] = useState(0)
  const [now, setNow] = useState(Date.now())
  const updateSession = useCallback((next: SystemSession) => setSession(next), [])
  const { metrics, connection, streamError } = useSessionStream<SystemMetric, SystemSession>(
    session?.id, updateSession, 'system',
  )
  const latest = metrics.at(-1)
  const running = session?.state === 'running'
  const totals = latest?.session_deltas ?? session?.counter_totals
  const warnings = [...new Set([
    ...(latest?.warnings ?? info?.warnings ?? []), ...(session?.counter_coverage ?? []),
  ])]
  const duration = session ? Math.max(0, Math.floor((
    (session.stopped_at ? Date.parse(session.stopped_at) : now) - Date.parse(session.started_at)
  ) / 1000)) : 0

  useEffect(() => {
    let disposed = false
    setLoading(true)
    systemApi.info().then(next => { if (!disposed) setInfo(next) })
      .catch(cause => { if (!disposed) { setInfo(undefined); setError(errorMessage(cause)) } })
      .finally(() => { if (!disposed) setLoading(false) })
    return () => { disposed = true }
  }, [refreshToken])
  useEffect(() => {
    let disposed = false
    systemApi.sessions(offset).then(page => {
      if (!disposed) { setHistory(page.items); setTotal(page.total) }
    }).catch(cause => { if (!disposed) setError(errorMessage(cause)) })
    return () => { disposed = true }
  }, [offset, refreshToken, session?.id, session?.state])
  useEffect(() => {
    const timer = window.setInterval(() => setNow(Date.now()), 1000)
    return () => window.clearInterval(timer)
  }, [])

  async function start() {
    setBusy(true); setError(null)
    try { setSession(await systemApi.start(interval)) }
    catch (cause) { setError(errorMessage(cause)) }
    finally { setBusy(false) }
  }
  async function stop() {
    if (!session) return
    setBusy(true); setError(null)
    try { setSession(await systemApi.stop(session.id)) }
    catch (cause) { setError(errorMessage(cause)) }
    finally { setBusy(false) }
  }

  return <PageLayout mode="system" onModeChange={onModeChange}>
      <header><p className="eyebrow">BACKEND HOST · SYSTEM-WIDE</p>
        <h1>System &amp; Network Monitoring</h1>
        <p className="muted mt-2">CPU, RAM, aggregate network traffic and disk activity. No process selection required.</p>
      </header>
      {(error || streamError || session?.error) && <div role="alert" className="alert">
        {error || streamError || session?.error}</div>}
      {session && session.state !== 'running' && <ReportProgress mode="system" sessionId={session.id} onOpen={() => onOpenReport?.(session.id)} />}
      <section className="panel mt-7" aria-label="System capture controls" aria-busy={loading}>
        <div className="flex flex-wrap gap-4 items-end">
          <div><label htmlFor="system-interval">System sampling (seconds)</label>
            <input id="system-interval" type="number" min="0.2" max="60" step="0.1"
              value={interval} disabled={running || busy}
              onChange={event => setIntervalSeconds(Number(event.target.value))} /></div>
          <button className="button-primary" disabled={loading || !info || busy || running
            || !Number.isFinite(interval) || interval < 0.2 || interval > 60} onClick={() => void start()}>
            <Play size={16} />Start system monitoring</button>
          <button className="button-secondary" disabled={busy || !running} onClick={() => void stop()}>
            <CircleStop size={16} />Stop system monitoring</button>
          <button className="button-secondary" disabled={loading} onClick={() => {
            setError(null); setRefreshToken(previous => previous + 1)
          }}><RefreshCw size={16} className={loading ? 'is-spinning' : undefined} />{loading ? 'Loading system…' : 'Refresh system'}</button>
        </div>
        <p className="muted text-xs mt-4">Network counters cover all visible interfaces, including virtual adapters. Disk I/O covers visible devices.
          These measurements are not attributed to an application. Missing values remain unavailable.</p>
      </section>
      <section className="session-strip" aria-label="System session status">
        <div><span className="label">STATUS</span><strong role="status"><StatusBadge value={session?.state ?? 'Ready'} /></strong></div>
        <div><span className="label">SCOPE</span><strong>System-wide · backend host</strong></div>
        <div><span className="label">DURATION</span><strong>{Math.floor(duration / 60)}m {duration % 60}s</strong></div>
        <div><span className="label">STREAM</span><strong><StatusBadge value={connection} /></strong></div>
      </section>
      <div className="chart-grid">
        <MetricChart title="System CPU" unit="%" field="cpu_percent" color="#087f8c" metrics={metrics} />
        <MetricChart title="System RAM" unit="%" field="ram_percent" color="#6854c6" metrics={metrics} />
        <MetricChart title="Upload rate" unit="KiB/s" field="upload_bytes_per_second" divisor={1024} color="#087f8c" metrics={metrics} />
        <MetricChart title="Download rate" unit="KiB/s" field="download_bytes_per_second" divisor={1024} color="#337bcc" metrics={metrics} />
        <MetricChart title="Disk read rate" unit="KiB/s" field="disk_read_bytes_per_second" divisor={1024} color="#b26720" metrics={metrics} />
        <MetricChart title="Disk write rate" unit="KiB/s" field="disk_write_bytes_per_second" divisor={1024} color="#98629b" metrics={metrics} />
      </div>
      <p className="muted text-xs mt-3">{latest ? `Latest sample: ${new Date(latest.timestamp).toLocaleString()} · Actual interval: ${value(latest.elapsed_seconds)}s` : 'No system samples collected yet.'}
        {' '}Rates use actual elapsed time. Charts retain 300 samples; SQLite retains all samples.</p>
      {warnings.length > 0 && <section className="alert" aria-label="Collection notices">
        <strong>Measurement availability</strong><ul className="list-disc pl-5 mt-2">
          {warnings.map(warning => <li key={warning}>{warning}</li>)}</ul>
      </section>}
      <section className="panel mt-7" aria-labelledby="system-memory-heading">
        <h2 id="system-memory-heading">RAM &amp; CPU details</h2>
        <p className="muted mt-3">Physical RAM (MiB): total {value(latest?.ram_total_bytes, 1024 ** 2)} · used {value(latest?.ram_used_bytes, 1024 ** 2)} · available {value(latest?.ram_available_bytes, 1024 ** 2)}</p>
        <details className="mt-3 text-sm"><summary>Per-core utilization (%)</summary>
          <div className="core-grid mt-3">{latest?.per_core_percent.map((percent, index) =>
            <div className="core-tile" key={index}><span>Core {index}</span><strong>{value(percent)}%</strong><div className="core-meter"><i style={{ width: percent == null ? 0 : `${Math.max(0, Math.min(100, percent))}%` }} /></div></div>) ?? 'No measured cores yet.'}</div></details>
      </section>
      <section className="panel mt-7" aria-labelledby="counter-heading">
        <h2 id="counter-heading">Network &amp; disk counters</h2>
        <p className="muted text-xs mt-2">Raw counters are cumulative host counters. Session deltas sum valid intervals;
          {session?.counter_coverage.length ? ' totals are partial because coverage was lost.' : ' totals cover observed intervals only.'}</p>
        <details className="mt-4"><summary>Explore raw counters and session deltas</summary><div tabIndex={0} className="overflow-x-auto mt-4"><table><thead><tr><th>Counter / unit</th><th>Raw cumulative</th><th>Session delta</th></tr></thead>
          <tbody>{[
            ['Sent bytes', 'network_bytes_sent', 'network', 'bytes_sent'],
            ['Received bytes', 'network_bytes_recv', 'network', 'bytes_recv'],
            ['Sent packets', 'network_packets_sent', 'network', 'packets_sent'],
            ['Received packets', 'network_packets_recv', 'network', 'packets_recv'],
            ['Receive errors', 'network_errin', 'network', 'errin'],
            ['Send errors', 'network_errout', 'network', 'errout'],
            ['Receive drops', 'network_dropin', 'network', 'dropin'],
            ['Send drops', 'network_dropout', 'network', 'dropout'],
            ['Disk bytes read', 'disk_read_bytes', 'disk', 'read_bytes'],
            ['Disk bytes written', 'disk_write_bytes', 'disk', 'write_bytes'],
            ['Disk read operations', 'disk_read_count', 'disk', 'read_count'],
            ['Disk write operations', 'disk_write_count', 'disk', 'write_count'],
          ].map(([label, field, group, key]) => <tr key={field}><td>{label}</td>
            <td>{value(latest?.[field as keyof SystemMetric] as number | null | undefined)}</td>
            <td>{value(totals?.[group as 'network' | 'disk'][key])}</td></tr>)}</tbody></table></div>
        </details><p className="muted text-sm mt-4">Average disk busy: {value(latest?.disk_busy_percent)}% (where supported; separate from storage usage).</p>
        <p className="muted text-sm mt-3">Interfaces: {latest ? Object.keys(latest.network_interfaces).join(', ') || 'Unavailable' :
          info?.interfaces.map(item => `${item.name} (${item.is_up ? 'up' : 'down'})`).join(', ') || 'Unavailable'}</p>
      </section>
      <section className="panel mt-7" aria-labelledby="storage-heading">
        <h2 id="storage-heading">Mounted storage capacity</h2>
        <div tabIndex={0} className="overflow-x-auto mt-4"><table><thead><tr><th>Volume</th><th>Total MiB</th><th>Used MiB</th><th>Available MiB</th><th>Used %</th></tr></thead>
          <tbody>{(latest?.storage ?? info?.storage ?? []).map(volume => <tr key={volume.mountpoint}>
            <td>{volume.mountpoint}</td><td>{value(volume.total_bytes, 1024 ** 2)}</td>
            <td>{value(volume.used_bytes, 1024 ** 2)}</td><td>{value(volume.free_bytes, 1024 ** 2)}</td>
            <td>{value(volume.used_percent)}</td></tr>)}</tbody></table></div>
      </section>
      <section className="panel mt-7" id="system-sessions" aria-labelledby="system-history-heading">
        <div className="flex justify-between gap-3"><h2 id="system-history-heading">System session history</h2><span className="muted text-sm">{total} sessions</span></div>
        {!history.length ? <p className="muted mt-4">No system sessions yet.</p> : <div tabIndex={0} className="overflow-x-auto mt-4"><table><thead><tr><th>Started</th><th>Status</th><th>Interval</th><th>Details</th></tr></thead>
          <tbody>{history.map(item => <tr key={item.id}><td>{new Date(item.started_at).toLocaleString()}</td>
            <td><StatusBadge value={item.state} /></td><td>{item.sample_interval_seconds}s</td><td><button className="text-button"
              disabled={busy || (running && item.id !== session?.id)} onClick={() => setSession(item)}
              aria-label={`View system session ${item.id}`}>View</button></td></tr>)}</tbody></table></div>}
        {total > 10 && <div className="flex gap-3 justify-end mt-4">
          <button className="button-secondary" disabled={offset === 0} onClick={() => setOffset(offset - 10)}>Previous</button>
          <button className="button-secondary" disabled={offset + 10 >= total} onClick={() => setOffset(offset + 10)}>Next</button></div>}
      </section>
      <footer>AppMonitor AI · System-wide measurements · Historical analytics and anomalies use recorded sessions.</footer>
  </PageLayout>
}
