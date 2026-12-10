import { useId, useState, type CSSProperties } from 'react'
import { Activity, Clock3 } from 'lucide-react'
import { Area, AreaChart, CartesianGrid, DefaultTooltipContent, Line, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { AnimatedNumber } from './AnimatedNumber'
import { HelpTip } from './HelpTip'

interface Props<T> {
  title: string; unit: string; field: keyof T; color: string; metrics: T[]; divisor?: number; syncId?: string; selectedTimestamp?: string
  allowMean?: boolean; onSelectTimestamp?: (timestamp: string) => void
}
const chartColors: Record<string, string> = {
  '#087f8c': 'var(--chart-cyan)', '#6854c6': 'var(--chart-violet)', '#337bcc': 'var(--chart-blue)',
  '#b26720': 'var(--chart-amber)', '#98629b': 'var(--chart-pink)',
}
const explanations: Record<string, string> = {
  'CPU utilization': 'How busy this process is. 100% uses one logical CPU; multi-core work can exceed 100%.',
  'Resident memory': 'Physical RAM currently held by this process, in MiB. Growth alone does not prove a memory leak.',
  Threads: 'The number of execution threads in this process. More threads do not always mean more work.',
  'System CPU': 'How busy all logical CPUs are together. This host-wide measurement ranges from 0 to 100%.',
  'System RAM': 'The share of physical RAM in use across the backend host. This is separate from process memory.',
  'Upload rate': 'Data sent across all visible network interfaces per second. Uses the actual time between samples.',
  'Download rate': 'Data received across all visible network interfaces per second. It is not attributed to one application.',
  'Disk read rate': 'Data read across visible disk devices per second. Storage capacity is a separate measurement.',
  'Disk write rate': 'Data written across visible disk devices per second. Missing or reset counters appear as gaps.',
}

export function MetricChart<T extends { timestamp: string }>({ title, unit, field, color, metrics, divisor, syncId, selectedTimestamp, allowMean = false, onSelectTimestamp }: Props<T>) {
  const id = useId().replaceAll(':', '')
  const [windowSize, setWindowSize] = useState(300)
  const [meanVisible, setMeanVisible] = useState(true)
  const samples = metrics.slice(-windowSize).map(metric => ({
    time: new Date(metric.timestamp).toLocaleTimeString(),
    stamp: Date.parse(metric.timestamp),
    value: typeof metric[field] === 'number' && Number.isFinite(metric[field])
      ? Number(metric[field]) / (divisor ?? (field === 'rss_bytes' ? 1024 ** 2 : 1)) : null,
  }))
  const data = samples.map((row, index) => {
    const window = allowMean ? samples.slice(Math.max(0, index - 4), index + 1).flatMap(item => item.value == null ? [] : [item.value]) : []
    return { ...row, mean: row.value == null || !window.length ? null : window.reduce((sum, value) => sum + value, 0) / window.length }
  })
  const latest = data.at(-1)?.value
  const values = data.flatMap(row => row.value == null ? [] : [row.value])
  const bounded = title === 'System CPU' || title === 'System RAM'
  const accent = chartColors[color] ?? color
  return <section className="panel chart-panel" aria-label={`${title} chart`} style={{ '--metric-color': accent } as CSSProperties}>
    <div className="metric-heading"><div className="flex items-center gap-2"><span className="metric-icon"><Activity size={15} /></span>
      <h2>{title}</h2><HelpTip label={title}>{explanations[title] ?? `Measured ${title.toLowerCase()} from the backend host. Missing measurements stay unavailable.`}</HelpTip></div>
      <span className="metric-unit">{unit}</span></div>
    {allowMean && <div className="chart-overlay-controls"><button className="chip-button" aria-pressed={meanVisible} onClick={() => setMeanVisible(!meanVisible)}>5-sample mean</button><span>Observed signal · dashed sample mean</span></div>}
    <div className="metric-reading"><p className="metric-value"><AnimatedNumber value={latest} /><span>{unit}</span></p>
      <span className="metric-sample-label">{latest == null ? 'Awaiting data' : 'Latest sample'}</span></div>
    {bounded && <div className="performance-gauge" role={latest == null ? 'img' : 'meter'} aria-label={`${title} performance gauge`}
      aria-valuemin={latest == null ? undefined : 0} aria-valuemax={latest == null ? undefined : 100} aria-valuenow={latest == null ? undefined : Math.min(100, Math.max(0, latest))}
      aria-valuetext={latest == null ? undefined : `${latest.toFixed(1)}%`} aria-description={latest == null ? 'Unavailable; no measured value' : undefined}>
      <span style={{ width: latest == null ? 0 : `${Math.min(100, Math.max(0, latest))}%` }} /></div>}
    {values.length ? <div className="chart" role="img" aria-label={`${title}: ${latest?.toFixed(1) ?? 'unavailable'} ${unit}`}>
      <ResponsiveContainer width="100%" height="100%" minWidth={0}>
        <AreaChart data={data} syncId={syncId} syncMethod="value" margin={{ top: 12, right: 8, bottom: 0, left: -10 }} onClick={state => {
          if (state.activeLabel != null && Number.isFinite(Number(state.activeLabel))) onSelectTimestamp?.(new Date(Number(state.activeLabel)).toISOString())
        }}>
          <defs><linearGradient id={`fill-${id}`} x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stopColor={accent} stopOpacity={0.23} /><stop offset="100%" stopColor={accent} stopOpacity={0} /></linearGradient></defs>
          <CartesianGrid vertical={false} strokeDasharray="3 5" stroke="var(--chart-grid)" />
          <XAxis dataKey="stamp" type="number" domain={['dataMin', 'dataMax']} tickFormatter={value => new Date(value).toLocaleTimeString()} minTickGap={65} tick={{ fontSize: 12, fill: 'var(--muted)' }} axisLine={false} tickLine={false} />
          <YAxis domain={bounded ? [0, 100] : [0, 'auto']} tick={{ fontSize: 12, fill: 'var(--muted)' }} axisLine={false} tickLine={false} />
          <Tooltip content={props => <DefaultTooltipContent {...props} accessibilityLayer={false} />} contentStyle={{ background: 'var(--surface-raised)', border: '1px solid var(--border)', borderRadius: 12, color: 'var(--text)', boxShadow: 'var(--shadow)' }}
            labelStyle={{ color: 'var(--muted)', marginBottom: 5 }} labelFormatter={value => new Date(Number(value)).toLocaleTimeString()} formatter={(value, name) => [`${Number(value).toLocaleString(undefined, { maximumFractionDigits: 2 })} ${unit}`, name === 'mean' ? '5-sample mean' : title]} />
          {selectedTimestamp && <ReferenceLine x={Date.parse(selectedTimestamp)} stroke="var(--text)" strokeDasharray="3 4" />}
          <Area type={title === 'Threads' ? 'stepAfter' : 'linear'} dataKey="value" stroke={accent} fill={`url(#fill-${id})`} strokeWidth={2}
            activeDot={{ r: 4, stroke: 'var(--surface)', strokeWidth: 2 }} dot={data.length === 1} isAnimationActive={false} connectNulls={false} />
          {allowMean && meanVisible && <Line type="linear" dataKey="mean" stroke="var(--chart-violet)" strokeDasharray="5 5" strokeWidth={1.5} dot={false} isAnimationActive={false} connectNulls={false} />}
        </AreaChart>
      </ResponsiveContainer>
    </div> : <div className="chart chart-empty"><span className="empty-orbit"><Activity size={25} strokeWidth={1.3} /></span>
      <p>{data.length ? 'Measurement unavailable' : 'Waiting for measured samples'}</p>
      <span>{data.length ? 'This source did not return a value.' : 'Start a capture to see real activity.'}</span></div>}
    <div className="chart-controls"><span><Clock3 size={12} />{data.length} samples</span>
      <select aria-label={`${title} visible samples`} value={windowSize} onChange={event => setWindowSize(Number(event.target.value))}>
        <option value={300}>Latest 300</option><option value={60}>Latest 60</option></select></div>
    {!!values.length && <details className="metric-details"><summary>Sample details</summary>
      {allowMean && <p className="muted text-xs mt-2">The dashed mean uses up to five measured samples in the visible window. Missing values are excluded and retain gaps; this is a sample mean, not a time-weighted mean.</p>}
      <p className="muted text-xs mt-2">Visible range: {Math.min(...values).toFixed(1)}–{Math.max(...values).toFixed(1)} {unit}. Missing samples remain gaps.</p>
      <div tabIndex={0} className="overflow-x-auto mt-2"><table><caption className="sr-only">Latest ten visible {title} samples</caption><thead><tr><th>Time</th><th>{unit}</th></tr></thead>
        <tbody>{data.slice(-10).reverse().map((row, index) => <tr key={index}><td>{row.time}</td><td>{row.value?.toFixed(2) ?? 'Unavailable'}</td></tr>)}</tbody></table></div>
    </details>}
  </section>
}
