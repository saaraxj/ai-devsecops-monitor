import { useId, useState, type CSSProperties } from 'react'
import { Activity, Clock3 } from 'lucide-react'
import { Area, AreaChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { AnimatedNumber } from './AnimatedNumber'
import { HelpTip } from './HelpTip'

interface Props<T> {
  title: string; unit: string; field: keyof T; color: string; metrics: T[]; divisor?: number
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

export function MetricChart<T extends { timestamp: string }>({ title, unit, field, color, metrics, divisor }: Props<T>) {
  const id = useId().replaceAll(':', '')
  const [windowSize, setWindowSize] = useState(300)
  const data = metrics.slice(-windowSize).map(metric => ({
    time: new Date(metric.timestamp).toLocaleTimeString(),
    value: typeof metric[field] === 'number' && Number.isFinite(metric[field])
      ? Number(metric[field]) / (divisor ?? (field === 'rss_bytes' ? 1024 ** 2 : 1)) : null,
  }))
  const latest = data.at(-1)?.value
  const values = data.flatMap(row => row.value == null ? [] : [row.value])
  const bounded = title === 'System CPU' || title === 'System RAM'
  const accent = chartColors[color] ?? color
  return <section className="panel chart-panel" aria-label={`${title} chart`} style={{ '--metric-color': accent } as CSSProperties}>
    <div className="metric-heading"><div className="flex items-center gap-2"><span className="metric-icon"><Activity size={15} /></span>
      <h2>{title}</h2><HelpTip label={title}>{explanations[title] ?? `Measured ${title.toLowerCase()} from the backend host. Missing measurements stay unavailable.`}</HelpTip></div>
      <span className="metric-unit">{unit}</span></div>
    <div className="metric-reading"><p className="metric-value"><AnimatedNumber value={latest} /><span>{unit}</span></p>
      <span className="metric-sample-label">{latest == null ? 'Awaiting data' : 'Latest sample'}</span></div>
    {bounded && <div className="performance-gauge" role="meter" aria-label={`${title} performance gauge`}
      aria-valuemin={0} aria-valuemax={100} aria-valuenow={latest == null ? undefined : Math.min(100, Math.max(0, latest))}
      aria-valuetext={latest == null ? 'Unavailable' : `${latest.toFixed(1)}%`}>
      <span style={{ width: latest == null ? 0 : `${Math.min(100, Math.max(0, latest))}%` }} /></div>}
    {values.length ? <div className="chart" role="img" aria-label={`${title}: ${latest?.toFixed(1) ?? 'unavailable'} ${unit}`}>
      <ResponsiveContainer width="100%" height="100%" minWidth={0}>
        <AreaChart data={data} margin={{ top: 12, right: 8, bottom: 0, left: -20 }}>
          <defs><linearGradient id={`fill-${id}`} x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stopColor={accent} stopOpacity={0.23} /><stop offset="100%" stopColor={accent} stopOpacity={0} /></linearGradient></defs>
          <CartesianGrid vertical={false} strokeDasharray="3 5" stroke="var(--chart-grid)" />
          <XAxis dataKey="time" minTickGap={65} tick={{ fontSize: 10, fill: 'var(--muted)' }} axisLine={false} tickLine={false} />
          <YAxis domain={bounded ? [0, 100] : [0, 'auto']} tick={{ fontSize: 10, fill: 'var(--muted)' }} axisLine={false} tickLine={false} />
          <Tooltip contentStyle={{ background: 'var(--surface-raised)', border: '1px solid var(--border)', borderRadius: 12, color: 'var(--text)', boxShadow: 'var(--shadow)' }}
            labelStyle={{ color: 'var(--muted)', marginBottom: 5 }} formatter={value => [`${Number(value).toLocaleString(undefined, { maximumFractionDigits: 2 })} ${unit}`, title]} />
          <Area type="linear" dataKey="value" stroke={accent} fill={`url(#fill-${id})`} strokeWidth={2}
            activeDot={{ r: 4, stroke: 'var(--surface)', strokeWidth: 2 }} dot={data.length === 1} isAnimationActive={false} connectNulls={false} />
        </AreaChart>
      </ResponsiveContainer>
    </div> : <div className="chart chart-empty"><span className="empty-orbit"><Activity size={25} strokeWidth={1.3} /></span>
      <p>{data.length ? 'Measurement unavailable' : 'Waiting for measured samples'}</p>
      <span>{data.length ? 'This source did not return a value.' : 'Start a capture to see real activity.'}</span></div>}
    <div className="chart-controls"><span><Clock3 size={12} />{data.length} samples</span>
      <select aria-label={`${title} visible samples`} value={windowSize} onChange={event => setWindowSize(Number(event.target.value))}>
        <option value={300}>Latest 300</option><option value={60}>Latest 60</option></select></div>
    {!!values.length && <details className="metric-details"><summary>Sample details</summary>
      <p className="muted text-xs mt-2">Visible range: {Math.min(...values).toFixed(1)}–{Math.max(...values).toFixed(1)} {unit}. Missing samples remain gaps.</p>
      <div className="overflow-x-auto mt-2"><table><caption className="sr-only">Latest ten visible {title} samples</caption><thead><tr><th>Time</th><th>{unit}</th></tr></thead>
        <tbody>{data.slice(-10).reverse().map((row, index) => <tr key={index}><td>{row.time}</td><td>{row.value?.toFixed(2) ?? 'Unavailable'}</td></tr>)}</tbody></table></div>
    </details>}
  </section>
}
