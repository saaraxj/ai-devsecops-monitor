import { CartesianGrid, Legend, Line, LineChart, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import type { Analysis, Anomaly } from '../services/analyticsApi'

export function HistoryChart({ analysis, field, anomalies }: { analysis: Analysis; field: string; anomalies: Anomaly[] }) {
  const statistics = analysis.summary.metrics?.[field]
  const unit = statistics?.unit ?? ''
  const divisor = unit.startsWith('bytes') ? 1024 ** 2 : 1
  const chartUnit = unit === 'bytes' ? 'MiB' : unit === 'bytes/s' ? 'MiB/s' : unit
  const data = (analysis.summary.series ?? []).map(row => ({
    time: Date.parse(row.timestamp),
    observed: typeof row[field] === 'number' ? Number(row[field]) / divisor : null,
    average: typeof row[`${field}_moving_average`] === 'number' ? Number(row[`${field}_moving_average`]) / divisor : null,
  }))
  return <section className="panel mt-5" aria-label="Historical graph">
    <h2>{field.replaceAll('_', ' ')} · {chartUnit}</h2>
    {!data.length ? <p className="muted py-8">No recorded samples available for this graph.</p> :
      <div className="mt-4" style={{ height: 300 }} role="img" aria-label={`Historical ${field} with moving average and anomaly markers`}>
        <ResponsiveContainer width="100%" height="100%" minWidth={0}>
          <LineChart data={data} margin={{ top: 8, right: 15, left: 0, bottom: 0 }}>
            <CartesianGrid strokeDasharray="3 3" />
            <XAxis type="number" dataKey="time" domain={['dataMin', 'dataMax']}
              tickFormatter={time => new Date(time).toLocaleTimeString()} minTickGap={65} tick={{ fontSize: 10 }} />
            <YAxis tick={{ fontSize: 11 }} /><Tooltip labelFormatter={time => new Date(Number(time)).toLocaleString()} />
            <Legend /><Line dataKey="observed" name="Observed" stroke="#087f8c" dot={data.length === 1} isAnimationActive={false} />
            <Line dataKey="average" name={`${analysis.summary.moving_window_seconds}s moving mean`} stroke="#6854c6" dot={false} isAnimationActive={false} />
            {anomalies.filter(item => item.metrics.includes(field)).map(item =>
              <ReferenceLine key={item.id} x={Date.parse(item.timestamp)} stroke="#b44336" strokeDasharray="4 3" />)}
          </LineChart>
        </ResponsiveContainer>
      </div>}
    <p className="muted text-xs mt-3">{analysis.summary.moving_average_method}. Nulls remain gaps. Markers reflect the current anomaly page.
      {analysis.summary.series_downsampled ? ' Historical display is downsampled to 1,000 points; statistics use all samples.' : ''}</p>
  </section>
}
