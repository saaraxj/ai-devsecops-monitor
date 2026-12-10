import { Database, Fingerprint, ShieldCheck } from 'lucide-react'
import InvestigationIntelligence from '../components/InvestigationIntelligence'
import type { InvestigationIntelligence as Intelligence } from '../services/investigationApi'
import { StatusBadge } from '../components/StatusBadge'
import { useEffect, useState } from 'react'
import type { MonitoringMode } from '../components/Sidebar'
import { PageLayout } from '../components/AppShell'
import { analyticsApi, analyticsError, type AnalysisMode, type Anomaly, type HistoricalSession } from '../services/analyticsApi'
import { investigationApi, type AgentAvailability, type AgentClaim, type AgentToolCall, type Investigation } from '../services/investigationApi'

const ACTIVE = new Set(['queued', 'collecting_evidence', 'selecting_tools', 'executing_tools', 'analyzing', 'verifying'])

function Claims({ title, section, claims, intelligence }: { title: string; section: string; claims: AgentClaim[] | undefined; intelligence?: Intelligence }) {
  const ranking = section === 'hypotheses' ? intelligence?.hypothesis_ranking : undefined
  const ordered = ranking ? ranking.map(item => ({ claim: claims?.[item.index], index: item.index })) : claims?.map((claim, index) => ({ claim, index }))
  const facts = new Map([...(intelligence?.profile.facts ?? []), ...(intelligence?.evidence_facts ?? [])].map(fact => [fact.id, fact.text]))
  return <section className={`panel mt-5 claim-panel claim-${section}`}><h2>{title}</h2>
    {ranking && <p className="muted text-xs mt-2">{intelligence?.ranking_method}</p>}
    {!claims?.length ? <p className="muted text-sm mt-3">No findings recorded in this section.</p> : <ol className="mt-3 space-y-5">
      {ordered?.map(({ claim, index }, position) => claim && <li key={index}>
        {ranking && <span className="subtle-badge mb-2">Hypothesis {position + 1}</span>}
        {claim.priority && <span className={`report-badge mb-2 priority-${claim.priority}`}>{claim.priority} priority</span>}
        <p className="text-sm">{claim.text}</p>
        {claim.confidence && !intelligence && <p className="muted text-xs mt-1">Legacy model opinion: {claim.confidence} (not a calculated evidence score)</p>}
        {intelligence && <p className="muted text-xs mt-2">{intelligence.claim_validation.find(item => item.section === section && item.index === index)?.status === 'structured_checks_passed' ? 'Structured values or quotes checked; interpretation unverified.' : 'Provenance checked; free-text interpretation unverified.'}</p>}
        {!!claim.fact_ids?.length && <div className="claim-support mt-3"><h3 className="text-xs font-semibold">Supporting evidence</h3><ul className="text-sm mt-2 space-y-2">{claim.fact_ids.map(id => <li key={id}>{facts.get(id) ?? id}</li>)}</ul></div>}
        {section === 'hypotheses' && <div className="text-sm mt-3"><p className="muted text-xs mb-2">Potential impact is not established by these saved hypotheses. Evidence scores describe the capture, not a probability for each cause.</p><h3 className="text-xs font-semibold">Contradictory evidence &amp; uncertainty</h3>
          {claim.contradictory_fact_ids?.length ? <ul className="mt-2 space-y-2">{claim.contradictory_fact_ids.map(id => <li key={id}>{facts.get(id) ?? id}</li>)}</ul> : <p className="muted text-xs mt-1">No contradictory facts cited. This is not confirmation.</p>}
          <ul className="list-disc pl-5 mt-2">{claim.uncertainties?.map(item => <li key={item}>{item}</li>)}</ul></div>}
        {claim.reasoning && <p className="text-sm mt-2">Reasoning: {claim.reasoning}</p>}
        {claim.expected_benefit && <p className="muted text-sm mt-2">Expected benefit: {claim.expected_benefit}</p>}
        {!!claim.verification_steps?.length && <details className="text-sm mt-2"><summary>Verification steps</summary><ol className="list-decimal pl-5 mt-2">{claim.verification_steps.map(step => <li key={step}>{step}</li>)}</ol></details>}
        <div className="flex gap-3 flex-wrap mt-2">{claim.evidence_ids.map(reference => <a key={reference} className="text-button"
          href={`#tool-${reference.replace('tool:', '')}`}>Evidence {reference.slice(-8)}</a>)}</div>
      </li>)}</ol>}

  </section>
}

function ProgressEvents({ events }: { events: Investigation['events'] }) {
  return <ol className="investigation-timeline text-sm space-y-3 mt-4">
    {events.map(event => <li key={event.id}><span className="muted">{new Date(event.timestamp).toLocaleTimeString()} · {event.state}</span><p>{event.summary}</p></li>)}
  </ol>
}

export default function InvestigationDashboard({ onModeChange }: { onModeChange?: (mode: MonitoringMode) => void }) {
  const [mode, setMode] = useState<AnalysisMode>('process')
  const [sessions, setSessions] = useState<HistoricalSession[]>([])
  const [sessionId, setSessionId] = useState('')
  const [sessionOffset, setSessionOffset] = useState(0)
  const [sessionTotal, setSessionTotal] = useState(0)
  const [anomalies, setAnomalies] = useState<Anomaly[]>([])
  const [anomalyId, setAnomalyId] = useState('')
  const [workloadContext, setWorkloadContext] = useState('')
  const [anomalyOffset, setAnomalyOffset] = useState(0)
  const [anomalyTotal, setAnomalyTotal] = useState(0)
  const [availability, setAvailability] = useState<AgentAvailability>()
  const [selectedId, setSelectedId] = useState('')
  const [investigation, setInvestigation] = useState<Investigation>()
  const [tools, setTools] = useState<AgentToolCall[]>([])
  const [history, setHistory] = useState<Investigation[]>([])
  const [historyOffset, setHistoryOffset] = useState(0)
  const [historyTotal, setHistoryTotal] = useState(0)
  const [refresh, setRefresh] = useState(0)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [now, setNow] = useState(Date.now())

  useEffect(() => {
    const timer = window.setInterval(() => setNow(Date.now()), 1000)
    return () => window.clearInterval(timer)
  }, [])
  useEffect(() => {
    let disposed = false
    Promise.all([analyticsApi.sessions(mode, sessionOffset), investigationApi.status()]).then(([page, config]) => {
      if (disposed) return
      const completed = page.items.filter(item => item.state !== 'running')
      setSessions(completed); setSessionTotal(page.total); setAvailability(config)
      setSessionId(previous => completed.some(item => item.id === previous) ? previous : completed[0]?.id ?? '')
    }).catch(cause => { if (!disposed) setError(analyticsError(cause)) })
    return () => { disposed = true }
  }, [mode, sessionOffset, refresh])
  useEffect(() => {
    let disposed = false
    if (!sessionId) { setAnomalies([]); return }
    analyticsApi.anomalies(mode, sessionId, anomalyOffset).then(page => {
      if (!disposed) { setAnomalies(page.items); setAnomalyTotal(page.total) }
    }).catch(cause => { if (!disposed) setError(analyticsError(cause)) })
    return () => { disposed = true }
  }, [mode, sessionId, anomalyOffset, refresh])
  useEffect(() => {
    let disposed = false
    investigationApi.history(mode, historyOffset).then(page => {
      if (!disposed) { setHistory(page.items); setHistoryTotal(page.total) }
    }).catch(cause => { if (!disposed) setError(analyticsError(cause)) })
    return () => { disposed = true }
  }, [mode, historyOffset, refresh, investigation?.status])
  useEffect(() => {
    let disposed = false
    let timer: ReturnType<typeof setTimeout>
    if (!selectedId) return
    async function poll() {
      try {
        const [record, calls] = await Promise.all([investigationApi.get(selectedId), investigationApi.tools(selectedId)])
        if (disposed) return
        setInvestigation(record); setTools(calls.items)
        if (ACTIVE.has(record.status)) timer = setTimeout(() => void poll(), 800)
      } catch (cause) { if (!disposed) setError(analyticsError(cause)) }
    }
    void poll()
    return () => { disposed = true; clearTimeout(timer) }
  }, [selectedId, refresh])

  async function start() {
    setBusy(true); setError(null)
    try {
      const result = await investigationApi.start(mode, sessionId, anomalyId || null, ...(workloadContext.trim() ? [workloadContext.trim()] : []))
      setSelectedId(result.id); setInvestigation(result); setTools([]); setRefresh(value => value + 1)
    } catch (cause) { setError(analyticsError(cause)) }
    finally { setBusy(false) }
  }
  async function decide(decision: 'approve' | 'reject') {
    if (!investigation?.approval) return
    setBusy(true); setError(null)
    try { setInvestigation(await investigationApi.decide(investigation.approval.id, decision)); setRefresh(value => value + 1) }
    catch (cause) { setError(analyticsError(cause)) }
    finally { setBusy(false) }
  }
  const approval = investigation?.approval
  const pending = approval?.status === 'pending'
  const expired = approval ? Date.parse(approval.expires_at) <= now : false

  return <PageLayout mode="investigation" onModeChange={onModeChange}><p className="eyebrow">BOUNDED DIAGNOSTICS · EVIDENCE FIRST</p><h1>AI Investigation</h1>
      <p className="muted mt-2">Gemini selects authorized tools through LangGraph. Source records, AI interpretations and hypotheses remain distinct.</p>
      <section className={`evidence-path panel mt-6${investigation ? ' has-record' : ''}`} aria-label="Evidence workflow">
        <div className="section-heading"><div><p className="eyebrow">FROM SIGNAL TO EXPLANATION</p><h2>A traceable investigation</h2></div><span className="subtle-badge">Human review stays in control</span></div>
        <ol className="evidence-steps"><li><span><Database size={21} /></span><h3>Observations</h3><p>Measured captures &amp; authorized source records</p></li><li><span><Fingerprint size={21} /></span><h3>Interpretation</h3><p>Evidence-linked hypotheses, with uncertainty</p></li><li><span><ShieldCheck size={21} /></span><h3>Human review</h3><p>Explicit approval before supported actions</p></li></ol>
        <p className="muted text-xs">A guide to the workflow, not a completion indicator. {investigation ? `${tools.length} tool records saved in this investigation.` : 'Choose a completed capture to begin.'}</p>
      </section>
      {error && <div role="alert" className="alert">{error}</div>}
      {!availability?.configured && availability?.reason && <div role="alert" className="alert">{availability.reason}</div>}
      <section className="panel mt-7" id="investigation-selection" aria-label="Investigation selection">
        <details className="investigation-setup" open={!investigation}><summary>Investigation setup · capture, scope &amp; workload context</summary>
        <div className="flex flex-wrap gap-4 items-end">
          <div><label htmlFor="investigation-mode">Investigation monitoring mode</label><select id="investigation-mode" value={mode} onChange={event => {
            setMode(event.target.value as AnalysisMode); setSessionId(''); setSessionOffset(0); setAnomalies([]); setAnomalyId('');
            setAnomalyOffset(0); setHistoryOffset(0); setInvestigation(undefined); setSelectedId(''); setTools([]); setError(null); setWorkloadContext('')
          }}><option value="process">Application</option><option value="system">System &amp; Network</option></select></div>
          <div className="flex-1"><label htmlFor="investigation-session">Investigation session</label><select id="investigation-session" value={sessionId}
            onChange={event => { setSessionId(event.target.value); setAnomalyId(''); setAnomalyOffset(0); setWorkloadContext('') }}>
            <option value="">Select a completed capture</option>{sessions.map(item => <option key={item.id} value={item.id}>{item.process_name ?? 'System'} · {new Date(item.started_at).toLocaleString()} · {item.id.slice(0, 8)}</option>)}</select></div>
          <div><label htmlFor="investigation-anomaly">Optional anomaly</label><select id="investigation-anomaly" value={anomalyId} onChange={event => setAnomalyId(event.target.value)}>
            <option value="">Entire selected capture</option>{anomalies.map(item => <option key={item.id} value={item.id}>{item.severity} · {item.kind} · {new Date(item.timestamp).toLocaleTimeString()}</option>)}</select></div>
          <button className="button-primary" disabled={!sessionId || !availability?.configured || busy || !!(investigation && ACTIVE.has(investigation.status))} onClick={() => void start()}>Start Investigation</button>
          <button className="button-secondary" onClick={() => { setError(null); setRefresh(value => value + 1) }}>Refresh investigations</button>
        </div>
        <div className="mt-4"><label htmlFor="workload-context">Optional workload context</label>
          <textarea id="workload-context" value={workloadContext} maxLength={2000} rows={2} placeholder="For example: exporting a video, downloading a file, or idle after a build"
            aria-describedby="workload-context-help" onChange={event => setWorkloadContext(event.target.value)} />
          <p className="muted text-xs mt-2" id="workload-context-help">Describe what you were doing during this capture. User-reported context helps compare explanations; it is not verified telemetry. Sent with this investigation only. {workloadContext.length}/2000</p></div>
        {!sessions.length && <p className="muted text-sm mt-3">No completed captures on this page. Monitoring continues independently of AI availability.</p>}
        <p className="muted text-xs mt-3">Starting sends bounded, redacted authorized evidence to your configured Gemini model. No key is sent to the browser.
          {availability?.configured ? ` Model: ${availability.model}; connection is checked during an investigation.` : ''}</p>
        <p className="muted text-xs mt-2">Authorized log aliases: {availability?.capabilities.logs.join(', ') || 'none'} · Source projects: {availability?.capabilities.projects.join(', ') || 'none'}.
          Bandit: {availability?.capabilities.bandit_available ? 'installed' : 'unavailable'} · Semgrep: {availability?.capabilities.semgrep_available ? 'installed' : 'unavailable'}.</p>
        <div className="flex gap-3 flex-wrap mt-3">
          {sessionTotal > 50 && <><button className="button-secondary" disabled={!sessionOffset} onClick={() => setSessionOffset(sessionOffset - 50)}>Previous captures</button>
            <button className="button-secondary" disabled={sessionOffset + 50 >= sessionTotal} onClick={() => setSessionOffset(sessionOffset + 50)}>Older captures</button></>}
          {anomalyTotal > 100 && <><button className="button-secondary" disabled={!anomalyOffset} onClick={() => { setAnomalyOffset(anomalyOffset - 100); setAnomalyId('') }}>Previous findings</button>
            <button className="button-secondary" disabled={anomalyOffset + 100 >= anomalyTotal} onClick={() => { setAnomalyOffset(anomalyOffset + 100); setAnomalyId('') }}>More findings</button></>}
        </div>
        </details>
      </section>
      {investigation && <>
        <section className="session-strip" aria-label="Investigation status">
          <div><span className="label">STATUS</span><strong role="status"><StatusBadge value={investigation.status} /></strong></div>
          <div><span className="label">SCOPE / SESSION</span><strong>{investigation.mode} · {(investigation.session_id ?? investigation.process_session_id ?? investigation.system_session_id)?.slice(0, 8)}</strong></div>
          <div><span className="label">TOOLS RECORDED</span><strong>{tools.length}</strong></div>
          <div><span className="label">MODEL</span><strong>{investigation.model}</strong></div>
        </section>
        {investigation.error && <div role="alert" className="alert">{investigation.error}</div>}
        <section className="panel investigation-progress mt-5"><div className="section-heading"><h2>Investigation progress</h2><span className="subtle-badge">{investigation.events.length} events recorded</span></div>
          <details className="event-trail" open={ACTIVE.has(investigation.status)}><summary>Explore the recorded event trail</summary>
          <ProgressEvents events={investigation.events.slice(-4)} />
          {investigation.events.length > 4 && <details className="mt-3"><summary>Show earlier events · {investigation.events.length - 4}</summary>
            <ProgressEvents events={investigation.events.slice(0, -4)} /></details>}</details></section>
        {investigation.conclusion.intelligence ? <InvestigationIntelligence value={investigation.conclusion.intelligence}><Claims title="Possible root causes · hypotheses" section="hypotheses" intelligence={investigation.conclusion.intelligence} claims={investigation.conclusion.hypotheses} /></InvestigationIntelligence> : !ACTIVE.has(investigation.status) && <section className="panel mt-5"><h2>Evidence scores unavailable</h2><p className="muted text-sm mt-2">This investigation has no enhanced evidence assessment. Historical findings remain readable; run a new investigation to calculate scores from the stored capture.</p></section>}
        <section className="panel mt-5" aria-label="Tool execution evidence"><h2>Collected source evidence</h2>
          <details className="source-evidence"><summary>{tools.length} source records · inspect the audit trail</summary>
          <p className="muted text-xs mt-2">Actual tool records; unavailable or denied diagnostics do not create findings. Structured values and quotations are checked when supplied; free-text interpretations remain qualified.</p>
          {!tools.length ? <p className="muted text-sm mt-4">No diagnostic tool has executed for this investigation.</p> : tools.map(call => <article key={call.id} id={`tool-${call.id}`} className="border-t mt-4 pt-4">
            <div className="flex gap-3 flex-wrap items-center"><h3 className="text-sm font-semibold">{call.ordinal}. {call.name.replaceAll('_', ' ')}</h3><StatusBadge value={call.status} />
              <span className="muted text-xs">{new Date(call.started_at).toLocaleTimeString()}</span></div>
            <details className="text-sm mt-2"><summary>Validated inputs &amp; actual result · evidence {call.id.slice(-8)}</summary>
              <pre tabIndex={0} className="evidence-json mt-3">{JSON.stringify({ inputs: call.arguments, result: call.result }, null, 2)}</pre></details>
          </article>)}
          </details>
        </section>
        <div className="claims-grid"><Claims title="AI observations · evidence-linked interpretations" section="observations" intelligence={investigation.conclusion.intelligence} claims={investigation.conclusion.observations} />
        {!investigation.conclusion.intelligence && <Claims title="Possible root causes · hypotheses" section="hypotheses" claims={investigation.conclusion.hypotheses} />}
        <Claims title="Recommendations" section="recommendations" intelligence={investigation.conclusion.intelligence} claims={investigation.conclusion.recommendations} /></div>
        <section className="panel mt-5"><h2>Uncertainty &amp; missing evidence</h2><ul className="list-disc pl-5 mt-3 text-sm">
          {investigation.conclusion.uncertainties?.map((item, index) => <li key={index}>{item}</li>)}</ul>
          {!investigation.conclusion.uncertainties?.length && <p className="muted text-sm mt-3">No AI uncertainty summary recorded. Review the tool availability and scope.</p>}</section>
        {approval && <section className="panel approval-panel mt-5" aria-label="Human approval">
          <h2>Human approval · read-only follow-up</h2>
          <p className="text-sm mt-3">Backend action: capture {approval.proposal.arguments.samples} new samples at {approval.proposal.arguments.interval_seconds}s intervals for this session's process identity or system scope. No target process or system settings are modified.</p>
          <dl className="text-sm mt-4 space-y-3"><div><dt className="font-semibold">AI-proposed reason</dt><dd>{approval.proposal.reason}</dd></div>
            <div><dt className="font-semibold">Expected impact (AI proposal)</dt><dd>{approval.proposal.expected_impact}</dd></div><div><dt className="font-semibold">Risks (AI proposal)</dt><dd>{approval.proposal.risks}</dd></div></dl>
          <p className="muted text-xs mt-3">Decision: {approval.decision ?? 'pending'} · Status: {approval.status} · Expires {new Date(approval.expires_at).toLocaleString()}{expired ? ' (expired)' : ''}</p>
          {pending && <div className="flex flex-wrap gap-3 mt-4"><button className="button-primary" disabled={busy || expired} onClick={() => void decide('approve')}>Approve read-only follow-up</button>
            <button className="button-secondary" disabled={busy || expired} onClick={() => void decide('reject')}>Reject follow-up</button></div>}
        </section>}
        <section className="panel mt-5" aria-label="Verification results"><h2>Verification results</h2>
          <p className="muted text-xs mt-2">Evidence-integrity checks or separately approved follow-up measurements; no remediation success is implied.</p>
          <pre tabIndex={0} className="evidence-json mt-3">{JSON.stringify(investigation.verification, null, 2)}</pre></section>
      </>}
      <section className="panel mt-5" aria-labelledby="investigation-history"><h2 id="investigation-history">Investigation history · {historyTotal}</h2>
        {!history.length ? <p className="muted mt-4">No investigations for this monitoring mode yet.</p> : <div tabIndex={0} className="overflow-x-auto mt-4"><table><thead><tr><th>Created</th><th>Session</th><th>Status</th><th>Details</th></tr></thead>
          <tbody>{history.map(item => <tr key={item.id}><td>{new Date(item.created_at).toLocaleString()}</td><td>{(item.process_session_id ?? item.system_session_id)?.slice(0, 8)}</td><td><StatusBadge value={item.status} /></td>
            <td><button className="text-button" aria-label={`View investigation ${item.id}`} onClick={() => { setSelectedId(item.id); setInvestigation(undefined); setTools([]); setRefresh(value => value + 1) }}>View</button></td></tr>)}</tbody></table></div>}
        {historyTotal > 25 && <div className="flex gap-3 mt-3"><button className="button-secondary" disabled={!historyOffset} onClick={() => setHistoryOffset(historyOffset - 25)}>Previous investigations</button>
          <button className="button-secondary" disabled={historyOffset + 25 >= historyTotal} onClick={() => setHistoryOffset(historyOffset + 25)}>Older investigations</button></div>}
      </section>
  </PageLayout>
}
