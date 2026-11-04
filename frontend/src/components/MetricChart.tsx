import {
  CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis,
} from 'recharts'
import type { Metric } from '../services/api'

interface Props {
  title: string
  unit: string
  field: 'cpu_percent' | 'rss_bytes' | 'threads'
  color: string
  metrics: Metric[]
}

export function MetricChart({ title, unit, field, color, metrics }: Props) {
  const data = metrics.map(metric => ({
    time: new Date(metric.timestamp).toLocaleTimeString(),
    value: field === 'rss_bytes' ? metric.rss_bytes / 1024 ** 2 : metric[field],
  }))
  const latest = data.at(-1)?.value
  return <section className="panel chart-panel" aria-label={`${title} chart`}>
    <div className="flex items-center justify-between gap-3">
      <h2>{title}</h2><span className="muted text-xs">{unit}</span>
    </div>
    <p className="metric-value" style={{ color }}>
      {latest === undefined ? '—' : latest.toLocaleString(undefined, { maximumFractionDigits: 1 })}
      <span className="ml-2 text-sm font-normal muted">{unit}</span>
    </p>
    {data.length ? <div className="chart" role="img" aria-label={`${title}: ${latest?.toFixed(1)} ${unit}`}>
      <ResponsiveContainer width="100%" height="100%" minWidth={0}>
        <LineChart data={data} margin={{ top: 8, right: 8, bottom: 0, left: -20 }}>
          <CartesianGrid strokeDasharray="3 3" stroke="#e5eaf0" />
          <XAxis dataKey="time" minTickGap={65} tick={{ fontSize: 10 }} />
          <YAxis domain={[0, 'auto']} tick={{ fontSize: 11 }} />
          <Tooltip formatter={value => [`${Number(value).toFixed(2)} ${unit}`, title]} />
          <Line type="linear" dataKey="value" stroke={color} strokeWidth={2}
            dot={data.length === 1} isAnimationActive={false} />
        </LineChart>
      </ResponsiveContainer>
    </div> : <p className="chart flex items-center justify-center muted text-sm">
      Waiting for measured samples
    </p>}
  </section>
}
