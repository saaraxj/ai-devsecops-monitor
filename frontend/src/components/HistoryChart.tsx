import { useState } from 'react'
import { CartesianGrid, Legend, Line, LineChart, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import type { Analysis, Anomaly } from '../services/analyticsApi'
import { metricLabel } from '../ui/metrics'
import { HelpTip } from './HelpTip'

export function HistoryChart({ analysis, field, anomalies }: { analysis: Analysis; field: string; anomalies: Anomaly[] }) {
  const [showMean, setShowMean] = useState(true)
  const [showMarkers, setShowMarkers] = useState(true)
  const [windowSize, setWindowSize] = useState('all')
  const statistics = analysis.summary.metrics?.[field]
  const unit = statistics?.unit ?? ''
  const divisor = unit.startsWith('bytes') ? 1024 ** 2 : 1
  const chartUnit = unit === 'bytes' ? 'MiB' : unit === 'bytes/s' ? 'MiB/s' : unit
  const series = analysis.summary.series ?? []
  const data = (windowSize === 'all' ? series : series.slice(-60)).map(row => ({
    time: Date.parse(row.timestamp),
    observed: typeof row[field] === 'number' ? Number(row[field]) / divisor : null,
    average: typeof row[`${field}_moving_average`] === 'number' ? Number(row[`${field}_moving_average`]) / divisor : null,
  }))
  return <section className="panel history-chart mt-5" aria-label="Historical graph">
    <div className="section-heading"><div><p className="eyebrow">SIGNAL EXPLORER</p>
      <div className="flex items-center gap-2"><h2>{metricLabel(field)} · {chartUnit}</h2>
        <HelpTip label="moving mean">A rolling average smooths short fluctuations to reveal a longer trend. The original measurements remain visible.</HelpTip></div></div>
      <div className="chart-options"><button className="chip-button" aria-pressed={showMean} disabled={!data.length} onClick={() => setShowMean(!showMean)}>Moving mean</button>
        <button className="chip-button" aria-pressed={showMarkers} disabled={!data.length} onClick={() => setShowMarkers(!showMarkers)}>Anomaly markers</button>
        <select aria-label="Historical visible samples" value={windowSize} onChange={event => setWindowSize(event.target.value)}><option value="all">Full capture</option><option value="60">Latest 60 samples</option></select></div>
    </div>
    {!data.length ? <p className="empty-state">No recorded samples available for this graph.</p> :
      <div className="mt-4" style={{ height: 300 }} role="img" aria-label={`Historical ${field} with ${showMean ? 'moving average' : 'observed values'} and ${showMarkers ? 'anomaly markers' : 'markers hidden'}`}>
        <ResponsiveContainer width="100%" height="100%" minWidth={0}>
          <LineChart data={data} margin={{ top: 8, right: 15, left: 0, bottom: 0 }}>
            <CartesianGrid vertical={false} stroke="var(--chart-grid)" strokeDasharray="3 5" />
            <XAxis type="number" dataKey="time" domain={['dataMin', 'dataMax']} axisLine={false} tickLine={false}
              tickFormatter={time => new Date(time).toLocaleTimeString()} minTickGap={65} tick={{ fontSize: 10, fill: 'var(--muted)' }} />
            <YAxis axisLine={false} tickLine={false} tick={{ fontSize: 11, fill: 'var(--muted)' }} />
            <Tooltip contentStyle={{ background: 'var(--surface-raised)', border: '1px solid var(--border)', borderRadius: 12, color: 'var(--text)' }}
              labelFormatter={time => new Date(Number(time)).toLocaleString()} formatter={value => `${Number(value).toLocaleString(undefined, { maximumFractionDigits: 2 })} ${chartUnit}`} />
            <Legend iconType="circle" iconSize={7} wrapperStyle={{ fontSize: 11, paddingTop: 14 }} />
            <Line dataKey="observed" name="Observed" stroke="var(--chart-cyan)" strokeWidth={2} dot={data.length === 1} isAnimationActive={false} />
            {showMean && <Line dataKey="average" name={`${analysis.summary.moving_window_seconds}s moving mean`} stroke="var(--chart-violet)" strokeWidth={2} strokeDasharray="5 3" dot={false} isAnimationActive={false} />}
            {showMarkers && anomalies.filter(item => item.metrics.includes(field)).map(item =>
              <ReferenceLine key={item.id} x={Date.parse(item.timestamp)} stroke="var(--danger)" strokeDasharray="4 3" />)}
          </LineChart>
        </ResponsiveContainer>
      </div>}
    <p className="muted text-xs mt-3">{analysis.summary.moving_average_method}. Nulls remain gaps. Markers reflect the current anomaly page.
      {analysis.summary.series_downsampled ? ' Historical display is downsampled to 1,000 points; statistics use all samples.' : ''}</p>
  </section>
}
