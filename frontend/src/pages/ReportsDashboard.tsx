import { useEffect, useState } from 'react'
import { Sidebar, type MonitoringMode } from '../components/Sidebar'
import { analyticsApi, analyticsError, type AnalysisMode, type HistoricalSession } from '../services/analyticsApi'
import { REPORT_ACTIVE, reportApi, type ReportInfo, type ReportPreview } from '../services/reportApi'
import type { AgentClaim } from '../services/investigationApi'

const value = (input: unknown): string => input == null ? 'Unavailable' : typeof input === 'object' ? JSON.stringify(input) :
  typeof input === 'number' ? input.toLocaleString(undefined, { maximumFractionDigits: 3 }) : String(input)

function Claims({ label, claims }: { label: string; claims?: AgentClaim[] }) {
  return <section className="mt-5"><h3>{label}</h3>
    {!claims?.length ? <p className="muted text-sm mt-2">No AI findings available.</p> : claims.map((claim, index) =>
      <div key={index} className="mt-3 text-sm"><p>{claim.text}</p><p className="muted text-xs mt-1">Evidence: {claim.evidence_ids.join(', ')}{claim.confidence ? ' · AI confidence: ' + claim.confidence : ''}</p></div>)}
  </section>
}

export default function ReportsDashboard({ onModeChange, initialSelection }: {
  onModeChange?: (mode: MonitoringMode) => void
  initialSelection?: { mode: AnalysisMode; sessionId: string }
}) {
  const [mode, setMode] = useState<AnalysisMode>(initialSelection?.mode ?? 'process')
  const [sessionId, setSessionId] = useState(initialSelection?.sessionId ?? '')
  const [sessions, setSessions] = useState<HistoricalSession[]>([])
  const [sessionOffset, setSessionOffset] = useState(0)
  const [sessionTotal, setSessionTotal] = useState(0)
  const [history, setHistory] = useState<ReportInfo[]>([])
  const [offset, setOffset] = useState(0)
  const [total, setTotal] = useState(0)
  const [selectedId, setSelectedId] = useState('')
  const [report, setReport] = useState<ReportInfo>()
  const [preview, setPreview] = useState<ReportPreview>()
  const [useAI, setUseAI] = useState(true)
  const [refresh, setRefresh] = useState(0)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    let disposed = false
    setLoading(true)
    analyticsApi.sessions(mode, sessionOffset).then(page => {
      if (disposed) return
      const complete = page.items.filter(item => item.state !== 'running')
      setSessions(complete); setSessionTotal(page.total)
      setSessionId(previous => complete.some(item => item.id === previous)
        || (initialSelection?.mode === mode && initialSelection.sessionId === previous && sessionOffset === 0)
        ? previous : complete[0]?.id || '')
    }).catch(cause => { if (!disposed) setError(analyticsError(cause)) })
      .finally(() => { if (!disposed) setLoading(false) })
    return () => { disposed = true }
  }, [mode, sessionOffset, refresh, initialSelection?.mode, initialSelection?.sessionId])

  useEffect(() => {
    setSelectedId(''); setReport(undefined); setPreview(undefined); setOffset(0)
  }, [mode, sessionId])

  useEffect(() => {
    let disposed = false
    let timer: ReturnType<typeof setTimeout>
    if (!sessionId) { setHistory([]); setTotal(0); return }
    async function poll() {
      try {
        const page = await reportApi.history(mode, sessionId, offset)
        if (disposed) return
        setHistory(page.items); setTotal(page.total)
        setSelectedId(previous => previous || page.items[0]?.id || '')
        if (page.items.some(item => REPORT_ACTIVE.has(item.status))) timer = setTimeout(() => void poll(), 1200)
      } catch (cause) { if (!disposed) setError(analyticsError(cause)) }
    }
    void poll()
    return () => { disposed = true; clearTimeout(timer) }
  }, [mode, sessionId, offset, refresh])

  useEffect(() => {
    let disposed = false
    let timer: ReturnType<typeof setTimeout>
    if (!selectedId) return
    async function poll() {
      try {
        const next = await reportApi.get(selectedId)
        if (disposed) return
        setReport(next)
        if (REPORT_ACTIVE.has(next.status)) timer = setTimeout(() => void poll(), 1000)
        else if (next.status === 'completed') {
          const data = await reportApi.preview(selectedId)
          if (!disposed) setPreview(data)
        }
      } catch (cause) { if (!disposed) setError(analyticsError(cause)) }
    }
    void poll()
    return () => { disposed = true; clearTimeout(timer) }
  }, [selectedId, refresh])

  function clearReport() { setSelectedId(''); setReport(undefined); setPreview(undefined); setOffset(0); setError(null) }
  async function generate() {
    setBusy(true); setError(null); setPreview(undefined)
    try {
      const result = await reportApi.generate(mode, sessionId, history.length > 0, useAI)
      setReport(result); setSelectedId(result.id); setRefresh(value => value + 1)
    } catch (cause) { setError(analyticsError(cause)) }
    finally { setBusy(false) }
  }
  const data = preview?.snapshot
  const ai = data?.investigation
  const active = report && REPORT_ACTIVE.has(report.status)
  return <div className="app-shell"><Sidebar mode="reports" onModeChange={onModeChange} />
    <main><p className="eyebrow">STORED CAPTURE · VERSIONED EVIDENCE</p><h1>Reports</h1>
      <p className="muted mt-2">Statistical and graphical reports for the original capture interval, with available AI findings.</p>
      {error && <div role="alert" className="alert">{error}</div>}
      <section className="panel mt-7" aria-label="Report selection">
        <div className="flex flex-wrap gap-4 items-end">
          <div><label htmlFor="report-mode">Report monitoring mode</label><select id="report-mode" value={mode} onChange={event => {
            setMode(event.target.value as AnalysisMode); setSessionId(''); setSessions([]); setHistory([]); setSessionOffset(0); clearReport()
          }}><option value="process">Application</option><option value="system">System &amp; Network</option></select></div>
          <div className="flex-1 min-w-0"><label htmlFor="report-session">Report session</label><select id="report-session" value={sessionId} onChange={event => {
            if (event.target.value === sessionId) return
            setSessionId(event.target.value); setHistory([]); clearReport()
          }}><option value="">{loading ? 'Loading captures…' : 'Select completed capture'}</option>
            {sessionId && !sessions.some(item => item.id === sessionId) && <option value={sessionId}>Selected capture · {sessionId}</option>}
            {sessions.map(item => <option key={item.id} value={item.id}>{item.process_name ?? 'System'} · {new Date(item.started_at).toLocaleString()} · {item.id.slice(0, 8)}</option>)}</select></div>
          <button className="button-primary" disabled={!sessionId || busy || !!active} onClick={() => void generate()}>{history.length ? 'Regenerate Report' : 'Generate Report'}</button>
          <button className="button-secondary" onClick={() => { setError(null); setRefresh(value => value + 1) }}>Refresh reports</button>
        </div>
        <label className="flex items-center gap-2 mt-4 text-sm"><input type="checkbox" checked={useAI} onChange={event => setUseAI(event.target.checked)} style={{ width: 16, height: 16 }} />
          Allow a new AI investigation if needed and configured (stored findings are reused)</label>
        <p className="muted text-xs mt-2">New investigations send authorized, redacted evidence to Gemini. A report never approves an action. Reports still generate without AI or a trained ML baseline.</p>
        {!loading && !sessions.length && <p className="muted mt-3">No completed captures on this page. Start and Stop either monitoring mode first.</p>}
        {sessionTotal > 50 && <div className="flex gap-3 mt-3">
          <button className="button-secondary" disabled={!sessionOffset} onClick={() => setSessionOffset(sessionOffset - 50)}>Previous captures</button>
          <button className="button-secondary" disabled={sessionOffset + 50 >= sessionTotal} onClick={() => setSessionOffset(sessionOffset + 50)}>Older captures</button></div>}
      </section>
      {report && <section className="panel mt-5" aria-label="Report generation status">
        <p role="status">Report: {report.status} · Version {report.version}</p>
        <p className="muted text-xs mt-2">Created {new Date(report.created_at).toLocaleString()} · {report.id}</p>
        {report.error && <div role="alert" className="alert">{report.error}</div>}
        {active && <p className="muted text-sm mt-3">Waiting and rendering run in the background; monitoring can continue.</p>}
        <div className="flex flex-wrap gap-4 mt-3">
          {report.artifacts.some(item => item.kind === 'pdf') && <a className="text-button" href={reportApi.pdf(report.id)}>Download PDF</a>}
          {report.artifacts.some(item => item.kind === 'csv') && <a className="text-button" href={reportApi.csv(report.id)}>Export metrics CSV</a>}
        </div>
      </section>}
      {report?.status === 'completed' && !preview && !error && <p className="muted mt-5">Loading report preview…</p>}
      {data && <article aria-label="Report preview">
        <section className="panel mt-5"><h2>Session details</h2><div className="overflow-x-auto mt-3"><table><tbody>
          {Object.entries(data.session).filter(([key]) => !['counter_totals', 'counter_coverage'].includes(key)).map(([key, item]) => <tr key={key}><th>{key.replaceAll('_', ' ')}</th><td>{value(item)}</td></tr>)}
        </tbody></table></div><p className="muted text-sm mt-3">Duration: {value(data.summary.duration_seconds)}s · Samples: {value(data.summary.sample_count)} · Analysis: {data.analysis.status}</p>
          <details className="mt-3 text-sm"><summary>Sampling, thresholds and ML availability</summary><pre className="evidence-json mt-2">{JSON.stringify({ sampling: data.summary.sampling, thresholds: data.analysis.config, ml: data.analysis.ml_status }, null, 2)}</pre></details></section>
        <section className="panel mt-5"><h2>Statistical summary</h2><div className="overflow-x-auto mt-3"><table><thead><tr><th>Metric / scope / unit</th><th>Mean</th><th>Min</th><th>Peak</th><th>P95</th><th>Change</th></tr></thead><tbody>
          {Object.entries(data.summary.metrics ?? {}).map(([key, stat]) => <tr key={key}><td>{key.replaceAll('_', ' ')}<br /><span className="muted">{stat.scope} · {stat.unit}</span></td>
            <td>{value(stat.mean)}</td><td>{value(stat.min)}</td><td>{value(stat.max)}</td><td>{value(stat.p95)}</td><td>{value(stat.net_change)}</td></tr>)}
        </tbody></table></div></section>
        <section className="panel mt-5"><h2>Known counter deltas</h2><pre className="evidence-json mt-3">{JSON.stringify(data.summary.counter_totals ?? {}, null, 2)}</pre>
          <details className="mt-3 text-sm"><summary>Last observed telemetry and storage (not interval averages)</summary><pre className="evidence-json mt-2">{JSON.stringify({ metrics: data.latest_metrics, storage: data.storage }, null, 2)}</pre></details></section>
        <section className="panel mt-5"><h2>Performance graphs</h2><p className="muted text-xs mt-2">Dashed red lines mark relevant included anomalies. Missing measurements remain gaps.</p>
          {!report?.artifacts.some(item => item.kind === 'figure') && <p className="muted mt-3">No numeric samples available for graphs.</p>}
          {report?.artifacts.filter(item => item.kind === 'figure').map(item => <img key={item.id} className="report-figure" src={reportApi.figure(report.id, item.name)} alt={item.name.replaceAll('_', ' ') + ' report graph with anomaly markers'} />)}
        </section>
        <section className="panel mt-5"><h2>Rule-based and Isolation Forest findings · {data.anomalies.total}</h2>
          {!data.anomalies.items.length ? <p className="muted mt-3">No stored findings. This is not proof of problem-free operation.</p> : data.anomalies.items.map(item => <div className="mt-4 text-sm border-t pt-3" key={item.id}>
            <strong>{item.severity} · {item.method} · {item.kind}</strong><p className="muted text-xs">{item.timestamp} – {item.ended_at}</p><p className="mt-2">{item.explanation}</p>
            <details className="mt-2"><summary>Measured anomaly evidence</summary><pre className="evidence-json mt-2">{JSON.stringify(item.evidence, null, 2)}</pre></details></div>)}
        </section>
        <section className="panel mt-5"><h2>AI investigation · {ai?.status ?? 'unavailable'}</h2>
          {ai?.reason && <p className="muted text-sm mt-3">{ai.reason}</p>}
          <p className="muted text-xs mt-2">Investigation: {ai?.id ?? 'none'} · Model: {ai?.model ?? 'unavailable'}. Source evidence and AI interpretations remain distinct.</p>
          <Claims label="AI observations · evidence-linked interpretations" claims={ai?.conclusion?.observations} />
          <Claims label="Possible root causes · unverified hypotheses" claims={ai?.conclusion?.hypotheses} />
          <Claims label="Recommendations" claims={ai?.conclusion?.recommendations} />
          <ul className="list-disc pl-5 muted mt-3 text-sm">{ai?.conclusion?.uncertainties?.map((item, index) => <li key={index}>{item}</li>)}</ul>
          <h3 className="mt-5">Diagnostic evidence and security observations</h3>
          {!ai?.tools?.length && <p className="muted text-sm mt-2">No diagnostic tool evidence available.</p>}
          {ai?.tools?.map(tool => <details className="mt-3 text-sm" key={tool.id}><summary>{tool.name} · {tool.status} · evidence {tool.id}</summary>
            <pre className="evidence-json mt-2">{JSON.stringify({ inputs: tool.arguments, result: tool.result }, null, 2)}</pre></details>)}
          <p className="muted text-xs mt-3">Static findings alone do not establish performance causation or complete security.</p>
          <details className="mt-4 text-sm"><summary>Approval decisions and verification</summary><pre className="evidence-json mt-2">{JSON.stringify({ approval: ai?.approval ?? null, verification: ai?.verification ?? null }, null, 2)}</pre></details>
        </section>
        <section className="panel mt-5"><h2>Availability and limitations</h2><ul className="list-disc pl-5 text-sm mt-3 space-y-2">{data.limitations.map((item, index) => <li key={index}>{item}</li>)}</ul></section>
      </article>}
      <section className="panel mt-5" id="report-history"><h2>Report history · {total}</h2>
        {!history.length ? <p className="muted mt-3">No reports for this capture yet.</p> : <div className="overflow-x-auto mt-3"><table><thead><tr><th>Version</th><th>Created</th><th>Status</th><th>Preview</th></tr></thead><tbody>
          {history.map(item => <tr key={item.id}><td>{item.version}</td><td>{new Date(item.created_at).toLocaleString()}</td><td>{item.status}</td><td><button className="text-button" aria-label={'View report ' + item.id} onClick={() => { setSelectedId(item.id); setReport(undefined); setPreview(undefined); setRefresh(value => value + 1) }}>View</button></td></tr>)}
        </tbody></table></div>}
        {total > 25 && <div className="flex gap-3 mt-3"><button className="button-secondary" disabled={!offset} onClick={() => setOffset(offset - 25)}>Previous reports</button><button className="button-secondary" disabled={offset + 25 >= total} onClick={() => setOffset(offset + 25)}>Older reports</button></div>}
      </section>
    </main>
  </div>
}
