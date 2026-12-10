import { metricLabel } from '../ui/metrics'
import { StatusBadge } from '../components/StatusBadge'
import { useEffect, useState } from 'react'
import type { MonitoringMode } from '../components/Sidebar'
import { PageLayout } from '../components/AppShell'
import { HelpTip } from '../components/HelpTip'
import { HistoryChart } from '../components/HistoryChart'
import { analyticsApi, analyticsError, type Analysis, type AnalysisMode, type Anomaly, type HistoricalSession, type ModelStatus } from '../services/analyticsApi'

const format = (value: number | null | undefined) => value == null ? 'Unavailable' :
  value.toLocaleString(undefined, { maximumFractionDigits: 3 })

export default function AnalyticsDashboard({ view, onModeChange, initialSelection }: {
  view: 'analytics' | 'anomalies'; onModeChange?: (mode: MonitoringMode) => void
  initialSelection?: { mode: AnalysisMode; sessionId: string }
}) {
  const [severity, setSeverity] = useState('all')
  const [findingSearch, setFindingSearch] = useState('')
  const [mode, setMode] = useState<AnalysisMode>(initialSelection?.mode ?? 'process')
  const [sessions, setSessions] = useState<HistoricalSession[]>([])
  const [totalSessions, setTotalSessions] = useState(0)
  const [page, setPage] = useState(0)
  const [selected, setSelected] = useState(initialSelection?.sessionId ?? '')
  const [analysis, setAnalysis] = useState<Analysis>()
  const [model, setModel] = useState<ModelStatus>()
  const [anomalies, setAnomalies] = useState<Anomaly[]>([])
  const [totalAnomalies, setTotalAnomalies] = useState(0)
  const [offset, setOffset] = useState(0)
  const [field, setField] = useState('cpu_percent')
  const [baselines, setBaselines] = useState<string[]>([])
  const [confirm, setConfirm] = useState(false)
  const [config, setConfig] = useState('{}')
  const [refresh, setRefresh] = useState(0)
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)
  const [loading, setLoading] = useState(true)
  const counterRows = Object.entries(analysis?.summary.counter_totals ?? {}).flatMap(([scope, values]) => {
    const entries: [string, unknown][] = values !== null && typeof values === 'object' ? Object.entries(values) : [[scope, values]]
    return entries.map(([name, measured]) => ({
      scope: mode === 'process' ? 'Process I/O' : scope === 'network' ? 'System network' : 'System disk',
      name: name.replace(/^io_/, '').replaceAll('_', ' '),
      unit: name.includes('bytes') ? 'bytes' : name.includes('packets') ? 'packets' : 'count',
      measured: typeof measured === 'number' ? measured : null,
    }))
  })

  useEffect(() => {
    let disposed = false
    setLoading(true)
    analyticsApi.sessions(mode, page).then(result => {
      if (disposed) return
      const completed = result.items.filter(item => item.state !== 'running')
      setSessions(completed); setTotalSessions(result.total)
      setSelected(previous => completed.some(item => item.id === previous) ? previous : completed[0]?.id ?? '')
    }).catch(cause => { if (!disposed) setError(analyticsError(cause)) })
      .finally(() => { if (!disposed) setLoading(false) })
    return () => { disposed = true }
  }, [mode, page, refresh])

  useEffect(() => {
    let disposed = false
    let timer: ReturnType<typeof setTimeout>
    async function load() {
      try {
        const nextModel = await analyticsApi.model(mode)
        if (disposed) return
        setModel(nextModel)
        let running = nextModel.training?.status === 'running'
        if (selected) {
          const [next, findings] = await Promise.all([
            analyticsApi.report(mode, selected), analyticsApi.anomalies(mode, selected, offset),
          ])
          if (disposed) return
          setAnalysis(next); setAnomalies(findings.items); setTotalAnomalies(findings.total)
          running ||= next.status === 'running'
        }
        if (running && !disposed) timer = setTimeout(() => void load(), 1000)
      } catch (cause) { if (!disposed) setError(analyticsError(cause)) }
    }
    void load()
    return () => { disposed = true; clearTimeout(timer) }
  }, [mode, selected, offset, refresh])

  async function analyze() {
    setBusy(true); setError(null)
    try {
      const parsed: unknown = JSON.parse(config)
      if (!parsed || typeof parsed !== 'object' || Array.isArray(parsed)) throw new Error('Rule overrides must be a JSON object.')
      await analyticsApi.analyze(mode, selected, parsed as Record<string, number>)
      setRefresh(value => value + 1)
    } catch (cause) { setError(analyticsError(cause)) }
    finally { setBusy(false) }
  }
  async function train() {
    setBusy(true); setError(null)
    try { await analyticsApi.train(mode, baselines); setRefresh(value => value + 1) }
    catch (cause) { setError(analyticsError(cause)) }
    finally { setBusy(false) }
  }

  const visibleAnomalies = anomalies.filter(item => (severity === 'all' || item.severity.toLowerCase() === severity)
    && `${item.kind} ${item.explanation} ${item.method}`.toLowerCase().includes(findingSearch.toLowerCase()))

  return <PageLayout mode={view} onModeChange={onModeChange}><p className="eyebrow">STORED MEASUREMENTS · {mode === 'process' ? 'APPLICATION' : 'SYSTEM-WIDE'}</p>
      <h1>{view === 'analytics' ? 'Performance Analytics' : 'Anomalies'}</h1>
      <p className="muted mt-2">Evidence from completed captures. Statistical outliers are observations, not confirmed causes.</p>
      {error && <div className="alert" role="alert">{error}</div>}
      <section className="panel mt-7" id="analysis-sessions" aria-label="Historical analysis selection" aria-busy={loading}>
        <div className="flex flex-wrap gap-4 items-end">
          <div><label htmlFor="analysis-mode">Analysis monitoring mode</label><select id="analysis-mode" value={mode}
            onChange={event => { setMode(event.target.value as AnalysisMode); setSelected(''); setAnalysis(undefined);
              setModel(undefined); setAnomalies([]); setField('cpu_percent'); setBaselines([]); setConfirm(false); setPage(0); setOffset(0); setError(null) }}>
            <option value="process">Application</option><option value="system">System &amp; Network</option></select></div>
          <div className="flex-1"><label htmlFor="analysis-session">Historical session</label><select id="analysis-session"
            value={selected} onChange={event => {
              if (event.target.value === selected) return
              setSelected(event.target.value); setAnalysis(undefined); setOffset(0); setError(null)
            }}>
            <option value="">{loading ? 'Loading history…' : 'Select completed session'}</option>
            {sessions.map(item => <option key={item.id} value={item.id}>
              {item.process_name ?? 'System'} · {new Date(item.started_at).toLocaleString()} · {item.id.slice(0, 8)} · {item.state}
            </option>)}</select></div>
          <button className="button-secondary" onClick={() => { setError(null); setRefresh(value => value + 1) }}>Refresh analytics</button>
          <button className="button-primary" disabled={!selected || busy || analysis?.status === 'running'} onClick={() => void analyze()}>Analyze / rerun</button>
        </div>
        {!loading && !sessions.length && <p className="muted mt-4">No completed sessions on this history page. Stop a capture first.</p>}
        {totalSessions > 50 && <div className="flex gap-3 mt-3"><button className="button-secondary" disabled={!page} onClick={() => setPage(page - 50)}>Previous sessions</button>
          <button className="button-secondary" disabled={page + 50 >= totalSessions} onClick={() => setPage(page + 50)}>Older sessions</button></div>}
        <details className="mt-4 text-sm"><summary>Rule threshold overrides (JSON)</summary>
          <label htmlFor="rule-config" className="mt-3">Overrides; empty object uses documented defaults</label>
          <textarea id="rule-config" value={config} onChange={event => setConfig(event.target.value)} rows={4} className="w-full border rounded p-3" />
          <p className="muted text-xs mt-2">For example: {JSON.stringify({ cpu_high_percent: 80, cpu_sustained_seconds: 5 })}.
            CPU process % can exceed 100 across cores; system CPU % is 0–100. Rerunning atomically replaces this session's findings.</p>
        </details>
      </section>
      {selected && <p className="muted text-sm mt-4" role="status">Analysis: {analysis?.status ?? 'loading'}{analysis?.generated_at ? ` · ${new Date(analysis.generated_at).toLocaleString()}` : ''}</p>}
      {analysis?.error && <div className="alert" role="alert">{analysis.error}</div>}
      {analysis?.status === 'not_analyzed' && <p className="muted mt-3">This historical session has no analysis yet. Select Analyze / rerun.</p>}
      {analysis?.status === 'running' && analysis.summary.sample_count !== undefined &&
        <p className="muted mt-3">Showing the previous completed result while analysis runs.</p>}
      {analysis?.generated_at && <details className="mt-3 text-sm"><summary>Thresholds used for this result</summary>
        <pre tabIndex={0} className="overflow-x-auto mt-2 text-xs">{JSON.stringify(analysis.config, null, 2)}</pre></details>}
      {view === 'analytics' && analysis?.summary.sample_count !== undefined && <>
        <section className="session-strip" aria-label="Session analytics summary">
          <div><span className="label">SAMPLES</span><strong>{analysis.summary.sample_count}</strong></div>
          <div><span className="label">DURATION</span><strong>{format(analysis.summary.duration_seconds)}s</strong></div>
          <div><span className="label">OBSERVED WINDOW</span><strong>{format(analysis.summary.observed_seconds)}s</strong></div>
          <div><span className="label">SAMPLING GAPS</span><strong>{analysis.summary.sampling?.gap_count}</strong></div>
        </section>
        <div className="mt-5"><label htmlFor="history-field">Historical metric</label><select id="history-field" value={field} onChange={event => setField(event.target.value)}>
          {Object.entries(analysis.summary.metrics ?? {}).map(([name, stat]) => <option key={name} value={name}>{metricLabel(name)} ({stat.unit})</option>)}</select></div>
        {analysis.summary.metrics?.[field] && <div className="analysis-readings" aria-label="Selected metric statistics">{([
          ['Sample mean', analysis.summary.metrics[field].mean], ['95th percentile', analysis.summary.metrics[field].p95], ['Observed peak', analysis.summary.metrics[field].max],
        ] as const).map(([label, value]) => <div key={label}><span>{label}</span><strong>{format(value)}<small>{analysis.summary.metrics?.[field]?.unit}</small></strong></div>)}</div>}
        <HistoryChart analysis={analysis} field={field} anomalies={anomalies} />
        <section className="panel mt-5"><div className="flex items-center gap-2"><h2>Statistics and trends</h2><HelpTip label="statistics">Mean is the average observed value. P95 means 95% of recorded values fall at or below this number. Missing values are excluded, not counted as zero.</HelpTip></div>
          <p className="muted text-xs mt-2">Mean is the observed sample mean. Time mean weights valid intervals; growth is a fitted per-second slope.
            Rates are weighted over their measured intervals. Cumulative counters use deltas below.</p>
          <div tabIndex={0} className="overflow-x-auto mt-4"><table><thead><tr><th>Metric / unit</th><th>Mean</th><th>Time mean</th><th>Min</th><th>Peak</th><th>P95</th><th>Net change</th><th>Growth / s</th><th>Trend</th><th>Missing</th></tr></thead>
            <tbody>{Object.entries(analysis.summary.metrics ?? {}).map(([name, stat]) => <tr key={name}>
              <td>{name.replaceAll('_', ' ')}<br /><span className="muted">{stat.unit} · {stat.scope}</span></td>
              <td>{format(stat.mean)}</td><td>{format(stat.time_weighted_mean)}</td><td>{format(stat.min)}</td>
              <td>{format(stat.max)}<br /><span className="muted text-xs">{stat.peak_at ? new Date(stat.peak_at).toLocaleTimeString() : ''}</span></td>
              <td>{format(stat.p95)}</td><td>{format(stat.net_change)}</td><td>{format(stat.growth_per_second)}</td><td>{stat.trend}</td><td>{stat.missing}</td>
            </tr>)}</tbody></table></div>
          <p className="muted text-xs mt-3">Measured interval seconds: min {format(analysis.summary.sampling?.min_seconds)} · mean {format(analysis.summary.sampling?.mean_seconds)} · max {format(analysis.summary.sampling?.max_seconds)}</p>
        </section>
        <section className="panel mt-5"><h2>Known counter deltas</h2>
          <div tabIndex={0} className="overflow-x-auto mt-3"><table><thead><tr><th>Scope</th><th>Counter</th><th>Unit</th><th>Measured change</th></tr></thead>
            <tbody>{counterRows.map(item => <tr key={`${item.scope}:${item.name}`}><td>{item.scope}</td><td>{item.name}</td><td>{item.unit}</td><td>{format(item.measured)}</td></tr>)}</tbody></table></div>
          <ul className="list-disc pl-5 mt-3 muted text-sm">{analysis.summary.caveats?.map(note => <li key={note}>{note}</li>)}</ul></section>
      </>}
      <section className="panel mt-5" aria-label="Detected anomalies"><div className="section-heading"><div><p className="eyebrow">DETECTION RESULTS</p><h2>Detected anomalies · {totalAnomalies}</h2></div><span className="subtle-badge">Rule-based + Isolation Forest</span></div>
        {!!anomalies.length && <><p className="muted text-xs mt-4">Severity distribution on this loaded result page · select a level to filter</p><div className="finding-overview">{['critical', 'high', 'medium', 'low'].map(level => {
          const count = anomalies.filter(item => item.severity.toLowerCase() === level).length
          return <button key={level} className={`finding-summary finding-${level}`} aria-pressed={severity === level} onClick={() => setSeverity(severity === level ? 'all' : level)}><span>{level}</span><strong>{count}</strong><span className="finding-share" aria-hidden="true"><i style={{ width: `${count / anomalies.length * 100}%` }} /></span><small>{count} of {anomalies.length} loaded findings</small></button>
        })}</div></>}
        {!!anomalies.length && <div className="finding-filters mt-4"><div><label htmlFor="finding-search">Search this result page</label><input id="finding-search" placeholder="Finding, explanation or method" value={findingSearch} onChange={event => setFindingSearch(event.target.value)} /></div>
          <div><label htmlFor="finding-severity">Severity</label><select id="finding-severity" value={severity} onChange={event => setSeverity(event.target.value)}><option value="all">All severities</option>{['low', 'medium', 'high', 'critical'].map(value => <option key={value} value={value}>{value[0].toUpperCase() + value.slice(1)}</option>)}</select></div><span className="muted text-xs">{visibleAnomalies.length} of {anomalies.length} on this page</span></div>}
        <p className="muted text-xs mt-2">{analysis?.ml_status.reason ?? analysis?.ml_status.inference ?? 'ML detection not evaluated yet.'} Rule-based detection is independent of ML availability.</p>
        {!anomalies.length ? <p className="muted py-5">No anomalies in this result page. This does not establish that the application is issue-free.</p> :
          <div tabIndex={0} className="overflow-x-auto mt-4"><table><thead><tr><th>Timestamp / end</th><th>Severity</th><th>Method</th><th>Finding / evidence</th><th>ML score</th></tr></thead>
            <tbody>{visibleAnomalies.map(item => <tr key={item.id}><td>{new Date(item.timestamp).toLocaleString()}<br />{new Date(item.ended_at).toLocaleTimeString()}</td>
              <td><StatusBadge value={item.severity} /></td><td>{item.method}</td>
              <td className="anomaly-description"><strong>{item.kind.replaceAll('_', ' ')}</strong><p>{item.explanation}</p>
                <details className="mt-2"><summary>Measured evidence / thresholds</summary><pre tabIndex={0} className="overflow-x-auto text-xs">{JSON.stringify(item.evidence, null, 2)}</pre></details></td>
              <td>{format(item.ml_score)}</td></tr>)}</tbody></table></div>}
        {!!anomalies.length && !visibleAnomalies.length && <p className="empty-state">No findings match these filters. Try another severity or search.</p>}
        {totalAnomalies > 100 && <div className="flex gap-3 mt-3"><button className="button-secondary" disabled={!offset} onClick={() => setOffset(offset - 100)}>Previous anomalies</button>
          <button className="button-secondary" disabled={offset + 100 >= totalAnomalies} onClick={() => setOffset(offset + 100)}>Next anomalies</button></div>}
      </section>
      <section className="panel mt-5" aria-label="Isolation Forest baseline"><p className="eyebrow">BASELINE LAB</p><h2>Isolation Forest baseline · {mode}</h2>
        <p className="muted mt-3">Model: {model?.ready ? 'Ready' : 'Unavailable'} · Training: {model?.training?.status ?? 'not started'}</p>
        {model?.reason && <p className="muted text-sm mt-2">{model.reason}</p>}
        {model?.training?.error && <div className="alert" role="alert">{model.training.error}</div>}
        {model?.metadata && <p className="muted text-sm mt-2">{model.metadata.training_rows} baseline samples · Features: {model.metadata.features.join(', ')} · contamination {model.metadata.contamination} · seed {model.metadata.seed}</p>}
        <label htmlFor="baseline-sessions" className="mt-4">Predominantly normal baseline sessions (multi-select)</label>
        <select id="baseline-sessions" multiple size={Math.min(5, Math.max(2, sessions.length))} value={baselines}
          style={{ height: 'auto' }} onChange={event => setBaselines(Array.from(event.target.selectedOptions, option => option.value))}>
          {sessions.filter(item => item.state === 'stopped').map(item => <option key={item.id} value={item.id}>{item.process_name ?? 'System'} · {item.id.slice(0, 8)} · {new Date(item.started_at).toLocaleString()}</option>)}</select>
        <label className="flex gap-2 items-center mt-3"><input type="checkbox" checked={confirm} onChange={event => setConfirm(event.target.checked)} style={{ width: 16, height: 16 }} />
          I selected predominantly normal baseline runs, not evaluation anomalies.</label>
        <p className="muted text-xs mt-2">At least 50 usable varying samples are required. Training sessions and overlapping captures are excluded from ML evaluation. Models and feature pipelines stay separate by mode; no Gemini key is needed.</p>
        <button className="button-primary mt-4" disabled={!confirm || !baselines.length || busy || model?.training?.status === 'running'} onClick={() => void train()}>Train baseline model</button>
      </section>
  </PageLayout>
}
