import { Area, AreaChart, Line, ResponsiveContainer } from 'recharts'
import { AnimatedNumber } from './AnimatedNumber'
import type { HomeSnapshot } from '../services/homeApi'

export function HomeGauge({ value, label, large = false }: { value: number | null; label: string; large?: boolean }) {
  const bounded = value == null || !Number.isFinite(value) ? null : Math.max(0, Math.min(100, value))
  return <div className={`home-gauge${large ? ' home-gauge-large' : ''}`} role={bounded == null ? 'img' : 'meter'} aria-label={label}
    aria-valuemin={bounded == null ? undefined : 0} aria-valuemax={bounded == null ? undefined : 100} aria-valuenow={bounded ?? undefined} aria-valuetext={bounded == null ? undefined : String(bounded)} aria-description={bounded == null ? 'Unavailable; no measured value' : undefined}>
    <svg viewBox="0 0 120 120" aria-hidden="true"><circle className="gauge-track" cx="60" cy="60" r="51" /><circle className="gauge-fill" cx="60" cy="60" r="51" pathLength="100" strokeDasharray="100" strokeDashoffset={100 - (bounded ?? 0)} /></svg>
    <div><strong><AnimatedNumber value={bounded} /></strong><span>{large ? '/ 100' : '%'}</span></div>
  </div>
}
export function MemorySegments({ value }: { value: number | null }) {
  const known = value != null && Number.isFinite(value)
  return <div className="memory-segments" aria-hidden="true">{Array.from({ length: 12 }, (_, index) =>
    <i key={index}><span style={{ height: `${known ? Math.max(0, Math.min(1, value / 100 * 12 - index)) * 100 : 0}%` }} /></i>)}</div>
}
export function HomeSparkline({ samples, field, secondField }: {
  samples: HomeSnapshot[]; field: 'cpu_percent' | 'ram_percent' | 'download_bytes_per_second'; secondField?: 'upload_bytes_per_second'
}) {
  return <div className="home-sparkline" role="img" aria-label={`Observed ${field.replaceAll('_', ' ')} trend; ${samples.length} snapshots`}>
    {samples.length >= 2 ? <ResponsiveContainer width="100%" height="100%" minWidth={0}>
      <AreaChart data={samples} margin={{ top: 8, bottom: 4, left: 1, right: 1 }}>
        <Area type="linear" dataKey={field} stroke="var(--chart-violet)" fill="var(--accent-soft)" strokeWidth={2} dot={samples.length === 1} isAnimationActive={false} connectNulls={false} />
        {secondField && <Line type="linear" dataKey={secondField} stroke="var(--chart-cyan)" strokeWidth={1.5} dot={false} isAnimationActive={false} connectNulls={false} />}
      </AreaChart>
    </ResponsiveContainer> : <span className="muted text-xs">Collecting measured history for the trend…</span>}
  </div>
}
