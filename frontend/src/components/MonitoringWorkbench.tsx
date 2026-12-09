import { useState } from 'react'
import { Crosshair, Pause, Play } from 'lucide-react'
import type { Metric } from '../services/api'
import { MetricChart } from './MetricChart'

const signals = [
  { title: 'CPU utilization', unit: '%', field: 'cpu_percent', color: '#087f8c', label: 'CPU' },
  { title: 'Resident memory', unit: 'MiB', field: 'rss_bytes', color: '#6854c6', label: 'Memory' },
  { title: 'Threads', unit: 'threads', field: 'threads', color: '#b26720', label: 'Threads' },
] as const

/** A frozen view never pauses the capture or changes persisted measurements. */
export function MonitoringWorkbench({ metrics, scope }: { metrics: Metric[]; scope: string }) {
  const [frozen, setFrozen] = useState<Metric[] | null>(null)
  const [selected, setSelected] = useState<string | null>(null)
  const [primary, setPrimary] = useState(0)
  const visible = frozen ?? metrics
  const found = selected == null ? -1 : visible.findIndex(sample => Date.parse(sample.timestamp) === Date.parse(selected))
  const index = found < 0 ? visible.length - 1 : found
  const sample = visible[index]
  const format = (value: number | undefined, unit: string, divisor = 1) =>
    value == null || !Number.isFinite(value) ? 'Unavailable' : `${(value / divisor).toLocaleString(undefined, { maximumFractionDigits: 1 })} ${unit}`
  return <section className="monitor-workbench" aria-label="Application telemetry workspace">
    <div className="workbench-toolbar"><div><span className="eyebrow">SIGNAL WORKSPACE</span><p className="muted">Hover linked charts; click or use the slider to inspect.</p></div>
      <button className="button-secondary" disabled={!visible.length} aria-pressed={!!frozen}
        onClick={() => { setFrozen(frozen ? null : [...metrics]); setSelected(null) }}>
        {frozen ? <Play size={15} /> : <Pause size={15} />}{frozen ? 'Resume view' : 'Pause view'}</button></div>
    <div className="signal-tabs" role="group" aria-label="Primary monitoring signal">{signals.map((signal, index) => <button key={signal.field} aria-pressed={primary === index} onClick={() => setPrimary(index)}>{signal.label}</button>)}</div>
    {frozen && <p className="view-paused" role="status">View paused. Capture and recording continue independently.</p>}
    <div className="monitor-grid">
      <MetricChart key={signals[primary].field} {...signals[primary]} metrics={visible} syncId={scope} selectedTimestamp={sample?.timestamp} onSelectTimestamp={setSelected} allowMean={primary !== 2} />
      <div className="monitor-aside">{signals.filter((_, index) => index !== primary).map(signal => <MetricChart key={signal.field} {...signal} metrics={visible} syncId={scope} selectedTimestamp={sample?.timestamp} onSelectTimestamp={setSelected} />)}</div>
    </div>
    <div className="sample-inspector"><div className="sample-inspector-heading"><Crosshair size={17} /><strong>{sample ? new Date(sample.timestamp).toLocaleString() : 'No measured sample selected'}</strong><span className="subtle-badge">{found < 0 ? 'Latest sample' : 'Selected sample'}</span></div>
      <dl><div><dt>CPU</dt><dd>{format(sample?.cpu_percent, '%')}</dd></div><div><dt>Resident memory</dt><dd>{format(sample?.rss_bytes, 'MiB', 1024 ** 2)}</dd></div><div><dt>Threads</dt><dd>{format(sample?.threads, '')}</dd></div></dl>
      <label htmlFor={`${scope}-sample`}>Inspect recorded sample · {visible.length ? index + 1 : 0} / {visible.length}</label>
      <input id={`${scope}-sample`} type="range" min={0} max={Math.max(0, visible.length - 1)} value={Math.max(0, index)} disabled={!visible.length}
        aria-valuetext={sample ? new Date(sample.timestamp).toLocaleString() : 'No samples'} onChange={event => setSelected(visible[Number(event.target.value)]?.timestamp ?? null)} />
      <p className="muted">{frozen ? 'A snapshot of the visible window. Resume to follow new measurements.' : 'Selection follows the latest sample until you choose a timestamp.'} Missing measurements remain unavailable.</p>
    </div>
  </section>
}
