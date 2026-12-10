import { StatusBadge } from '../components/StatusBadge'
import { Download, FileText } from 'lucide-react'
import { useEffect, useState } from 'react'
import type { MonitoringMode } from '../components/Sidebar'
import { PageLayout } from '../components/AppShell'
import { analyticsApi, analyticsError, type AnalysisMode, type HistoricalSession } from '../services/analyticsApi'
import { REPORT_ACTIVE, reportApi, type ReportInfo, type ReportPreview } from '../services/reportApi'
import { ReportDocument } from '../components/ReportDocument'

const reportTime = (stamp: string) => {
  const date = new Date(stamp)
  return Number.isNaN(date.getTime()) ? 'Not available' : new Intl.DateTimeFormat('en-GB', {
    dateStyle: 'medium', timeStyle: 'medium', timeZone: 'UTC',
  }).format(date) + ' UTC'
}

export default function ReportsDashboard({ onModeChange, initialSelection }: {
  onModeChange?: (mode: MonitoringMode) => void
  initialSelection?: { mode: AnalysisMode; sessionId: string; reportId?: string }
}) {
  const [mode, setMode] = useState<AnalysisMode>(initialSelection?.mode ?? 'process')
  const [sessionId, setSessionId] = useState(initialSelection?.sessionId ?? '')
  const [sessions, setSessions] = useState<HistoricalSession[]>([])
  const [sessionOffset, setSessionOffset] = useState(0)
  const [sessionTotal, setSessionTotal] = useState(0)
  const [history, setHistory] = useState<ReportInfo[]>([])
  const [offset, setOffset] = useState(0)
  const [total, setTotal] = useState(0)
  const [selectedId, setSelectedId] = useState(initialSelection?.reportId ?? '')
  const [report, setReport] = useState<ReportInfo>()
  const [preview, setPreview] = useState<ReportPreview>()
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
    setSelectedId(initialSelection?.mode === mode && initialSelection.sessionId === sessionId ? initialSelection.reportId ?? '' : '')
    setReport(undefined); setPreview(undefined); setOffset(0)
  }, [mode, sessionId, initialSelection?.mode, initialSelection?.sessionId, initialSelection?.reportId])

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
      const result = await reportApi.generate(mode, sessionId, history.length > 0, false)
      setReport(result); setSelectedId(result.id); setRefresh(value => value + 1)
    } catch (cause) { setError(analyticsError(cause)) }
    finally { setBusy(false) }
  }
  const active = report && REPORT_ACTIVE.has(report.status)
  return <PageLayout mode="reports" onModeChange={onModeChange}><p className="eyebrow">STORED CAPTURE · VERSIONED EVIDENCE</p><h1>Reports</h1>
      <p className="muted mt-2">Statistical and graphical reports for the original capture interval, with available AI findings.</p>
      {error && <div role="alert" className="alert">{error}</div>}
      <section className="panel mt-7" aria-label="Report selection" aria-busy={loading}>
        <div className="flex flex-wrap gap-4 items-end">
          <div><label htmlFor="report-mode">Report monitoring mode</label><select id="report-mode" value={mode} onChange={event => {
            if (event.target.value === mode) return
            setMode(event.target.value as AnalysisMode); setSessionId(''); setSessions([]); setHistory([]); setSessionOffset(0); clearReport()
          }}><option value="process">Application</option><option value="system">System &amp; Network</option></select></div>
          <div className="flex-1 min-w-0"><label htmlFor="report-session">Report session</label><select id="report-session" value={sessionId} onChange={event => {
            if (event.target.value === sessionId) return
            setSessionId(event.target.value); setHistory([]); clearReport()
          }}><option value="">{loading ? 'Loading captures…' : 'Select completed capture'}</option>
            {sessionId && !sessions.some(item => item.id === sessionId) && <option value={sessionId}>Selected capture · {sessionId}</option>}
            {sessions.map(item => <option key={item.id} value={item.id}>{item.process_name ?? 'System'} · {reportTime(item.started_at)}</option>)}</select></div>
          <button className="button-primary" disabled={!sessionId || busy || !!active} onClick={() => void generate()}>{history.length ? 'Regenerate Report' : 'Generate Report'}</button>
          <button className="button-secondary" onClick={() => { setError(null); setRefresh(value => value + 1) }}>Refresh reports</button>
        </div>
        <p className="muted text-sm mt-4">Reports reuse saved investigations and confidence scores. No Gemini requests or diagnostic actions are started by generation, regeneration or downloads.</p>
        <p className="muted text-xs mt-2">For new AI findings, start an investigation in AI Investigation, then regenerate. Reports remain available with measured evidence when AI or ML is unavailable.</p>
        {onModeChange && <button className="text-button mt-3" onClick={() => onModeChange('investigation')}>Open AI Investigation</button>}
        {!loading && !sessions.length && <p className="muted mt-3">No completed captures on this page. Start and Stop either monitoring mode first.</p>}
        {sessionTotal > 50 && <div className="flex gap-3 mt-3">
          <button className="button-secondary" disabled={!sessionOffset} onClick={() => setSessionOffset(sessionOffset - 50)}>Previous captures</button>
          <button className="button-secondary" disabled={sessionOffset + 50 >= sessionTotal} onClick={() => setSessionOffset(sessionOffset + 50)}>Older captures</button></div>}
      </section>
      {report && <section className="panel mt-5" aria-label="Report generation status">
        <div className="section-heading"><p role="status" className="report-status"><FileText size={20} />Report: {report.status} · Version {report.version}</p><span className="subtle-badge">Immutable snapshot</span></div>
        <p className="muted text-xs mt-2">Created {reportTime(report.created_at)}</p>
        {report.error && <div role="alert" className="alert">{report.error}</div>}
        {active && <p className="muted text-sm mt-3">Waiting and rendering run in the background; monitoring can continue.</p>}
        <div className="flex flex-wrap gap-4 mt-3">
          {report.artifacts.some(item => item.kind === 'pdf') && <a className="button-primary" href={reportApi.pdf(report.id)}><Download size={15} />Download PDF</a>}
          {report.artifacts.some(item => item.kind === 'csv') && <a className="button-secondary" href={reportApi.csv(report.id)}><Download size={15} />Export metrics CSV</a>}
        </div>
      </section>}
      {report?.status === 'completed' && !preview && !error && <p className="muted mt-5">Loading report preview…</p>}
      {preview && <ReportDocument preview={preview} />}
      <section className="panel mt-5" id="report-history"><h2>Report history · {total}</h2>
        {!history.length ? <p className="muted mt-3">No reports for this capture yet.</p> : <div tabIndex={0} className="overflow-x-auto mt-3"><table><thead><tr><th>Version</th><th>Created</th><th>Status</th><th>Preview</th></tr></thead><tbody>
          {history.map(item => <tr key={item.id}><td>{item.version}</td><td>{reportTime(item.created_at)}</td><td><StatusBadge value={item.status} /></td><td><button className="text-button" aria-label={'View report ' + item.id} onClick={() => { setSelectedId(item.id); setReport(undefined); setPreview(undefined); setRefresh(value => value + 1) }}>View</button></td></tr>)}
        </tbody></table></div>}
        {total > 25 && <div className="flex gap-3 mt-3"><button className="button-secondary" disabled={!offset} onClick={() => setOffset(offset - 25)}>Previous reports</button><button className="button-secondary" disabled={offset + 25 >= total} onClick={() => setOffset(offset + 25)}>Older reports</button></div>}
      </section>
  </PageLayout>
}
