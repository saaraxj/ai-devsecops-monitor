import {
  CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis,
} from 'recharts'
interface Props<T> {
  title: string
  unit: string
  field: keyof T
  color: string
  metrics: T[]
  divisor?: number
}

export function MetricChart<T extends { timestamp: string }>({
  title, unit, field, color, metrics, divisor,
}: Props<T>) {
  const data = metrics.map(metric => ({
    time: new Date(metric.timestamp).toLocaleTimeString(),
    value: typeof metric[field] === 'number' && Number.isFinite(metric[field])
      ? Number(metric[field]) / (divisor ?? (field === 'rss_bytes' ? 1024 ** 2 : 1)) : null,
  }))
  const latest = data.at(-1)?.value
  return <section className="panel chart-panel" aria-label={`${title} chart`}>
    <div className="flex items-center justify-between gap-3">
      <h2>{title}</h2><span className="muted text-xs">{unit}</span>
    </div>
    <p className="metric-value" style={{ color }}>
      {latest == null ? '—' : latest.toLocaleString(undefined, { maximumFractionDigits: 1 })}
      <span className="ml-2 text-sm font-normal muted">{unit}</span>
    </p>
    {data.some(point => point.value !== null) ? <div className="chart" role="img" aria-label={`${title}: ${latest?.toFixed(1) ?? 'unavailable'} ${unit}`}>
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
      {data.length ? 'Measurement unavailable' : 'Waiting for measured samples'}
    </p>}
  </section>
}
