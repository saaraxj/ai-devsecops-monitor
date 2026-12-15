import { useEffect, useState } from 'react'
import { ArrowRight, FileSearch, RefreshCw, ShieldCheck, ShieldQuestion } from 'lucide-react'
import { PageLayout } from '../components/AppShell'
import { StatusBadge } from '../components/StatusBadge'
import type { MonitoringMode } from '../components/Sidebar'
import { errorMessage } from '../services/api'
import { securityApi, type SecurityAudit, type SecurityAvailability, type SecurityLevel } from '../services/securityApi'
import '../security.css'

const scanners = ['pip-audit', 'npm-audit', 'bandit', 'semgrep'] as const
const active = (audit?: SecurityAudit) => !!audit && ['queued', 'running'].includes(audit.status)
export default function DevSecOpsDashboard({ onModeChange }: { onModeChange?: (mode: MonitoringMode) => void }) {
  const [availability, setAvailability] = useState<SecurityAvailability>()
  const [project, setProject] = useState('')
  const [threshold, setThreshold] = useState<SecurityAvailability['threshold']>('high')
  const [authorized, setAuthorized] = useState(false)
  const [useAI, setUseAI] = useState(false)
  const [audit, setAudit] = useState<SecurityAudit>()
  const [history, setHistory] = useState<SecurityAudit[]>([])
  const [total, setTotal] = useState(0)
  const [offset, setOffset] = useState(0)
  const [refresh, setRefresh] = useState(0)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [search, setSearch] = useState('')
  const [level, setLevel] = useState<SecurityLevel | 'all'>('all')
  useEffect(() => {
    let disposed = false
    Promise.all([securityApi.status(), securityApi.history(offset)]).then(([config, page]) => {
      if (disposed) return
      setAvailability(config); setHistory(page.items); setTotal(page.total)
      if (!project) setThreshold(config.threshold)
    }).catch(cause => { if (!disposed) setError(errorMessage(cause)) })
    return () => { disposed = true }
  }, [offset, refresh, project])
  const id = audit?.id
  const running = active(audit)
  useEffect(() => {
    if (!id || !running) return
    let disposed = false
    let timer: ReturnType<typeof setTimeout>
    async function poll() {
      try {
        const next = await securityApi.get(id!)
        if (disposed) return
        setAudit(next)
        if (active(next)) timer = setTimeout(() => void poll(), 1500)
        else setRefresh(value => value + 1)
      } catch (cause) { if (!disposed) { setError(errorMessage(cause)); timer = setTimeout(() => void poll(), 3000) } }
    }
    void poll()
    return () => { disposed = true; clearTimeout(timer) }
  }, [id, running])
  async function start(rescan = false) {
    setBusy(true); setError('')
    try { setAudit(await securityApi.start(project, threshold, useAI, rescan ? audit?.id : undefined)); setSearch(''); setLevel('all'); setRefresh(value => value + 1) }
    catch (cause) { setError(errorMessage(cause)) }
    finally { setBusy(false) }
  }
  async function view(item: SecurityAudit) {
    setBusy(true); setError('')
    try { setAudit(await securityApi.get(item.id)); setProject(item.project); setAuthorized(false); setSearch(''); setLevel('all') }
    catch (cause) { setError(errorMessage(cause)) }
    finally { setBusy(false) }
  }
  const findings = audit?.findings ?? []
  const visible = findings.filter(f => (level === 'all' || f.severity === level) && `${f.vulnerability_id} ${f.package ?? ''} ${f.file ?? ''} ${f.description}`.toLowerCase().includes(search.toLowerCase()))
  const finished = !!audit && !running
  const canRun = !!project && authorized && !busy && !running
  return <PageLayout mode="devsecops" onModeChange={onModeChange}>
    <header className="section-heading"><div><p className="eyebrow">AUTHORIZED EVIDENCE · MANUAL REMEDIATION</p><h1>DevSecOps</h1><p className="muted mt-2">Find the exposure. Review the evidence. Verify your manual fixes.</p></div><ShieldCheck className="security-brand" size={35} /></header>
    {error && <div className="alert" role="alert">{error}</div>}
    <section className="panel mt-6 security-controls" aria-label="Security audit authorization">
      <div className="security-inputs"><div><label htmlFor="security-project">Authorized project</label><select id="security-project" value={project} disabled={running || busy} onChange={e => { setProject(e.target.value); setAuthorized(false) }}><option value="">Select an authorized alias</option>{availability?.projects.map(alias => <option key={alias} value={alias}>{alias}</option>)}</select></div>
        <div><label htmlFor="security-threshold">Gate threshold</label><select id="security-threshold" value={threshold} disabled={running || busy} onChange={e => setThreshold(e.target.value as SecurityAvailability['threshold'])}>{['low', 'medium', 'high', 'critical'].map(value => <option key={value} value={value}>{value[0].toUpperCase() + value.slice(1)} and above</option>)}</select></div>
        <button className="button-primary" disabled={!canRun} onClick={() => void start()}><FileSearch size={16} />Run Audit</button>
        <button className="button-secondary" disabled={!canRun || !finished || audit.project !== project} onClick={() => void start(true)}><RefreshCw size={15} />Re-scan</button></div>
      <label className="security-consent"><input type="checkbox" checked={authorized} disabled={running} onChange={e => setAuthorized(e.target.checked)} /><span>I authorize a read-only audit of the selected configured project. Dependency names and versions may be sent to PyPI/npm advisory services.</span></label>
      <label className="security-consent"><input type="checkbox" checked={useAI} disabled={!availability?.ai_configured || running} onChange={e => setUseAI(e.target.checked)} /><span>Include Gemini scanner selection and remediation review. Redacted findings are sent to the configured model and may consume provider quota.</span></label>
      {!availability?.ai_configured && <p className="muted text-xs">Gemini unavailable. Deterministic scanning, recommendations and the gate remain available.</p>}
      {availability && !availability.projects.length && <p className="alert">No project directories are authorized. Configure AGENT_SCAN_ROOTS aliases in backend settings and restart. The browser never accepts arbitrary paths.</p>}
      {availability?.configuration_error && <p className="alert">{availability.configuration_error}</p>}
      <p className="muted text-xs mt-3">No package installation, project scripts, automatic fixes or PR creation. A passing result covers only the declared supported scope.</p>
    </section>
    <div className="security-workspace mt-5"><section className="panel security-gate" aria-label="Security gate"><p className="eyebrow">DETERMINISTIC POLICY</p><div className="section-heading"><h2>Security gate</h2><ShieldQuestion size={22} /></div>
      <strong className={`security-gate-value gate-${audit?.gate.status ?? 'incomplete'}`} role="status">{running ? 'Audit in progress' : audit ? audit.gate.status : 'Not evaluated'}</strong>
      <p className="muted text-xs">{audit ? `Project: ${audit.project} · ${new Date(audit.started_at).toLocaleString()}` : 'No audit selected'}</p>
      <p className="muted">{audit ? `Threshold: ${audit.threshold} and above` : 'Run an explicitly authorized audit to evaluate this project.'}</p>
      {audit && <><p className="muted text-xs mt-3">{audit.gate.blocking_count ?? '—'} blocking findings · {audit.gate.unknown_severity_count ?? '—'} with unknown severity</p><p className="muted text-xs mt-2">{audit.gate.reason ?? 'Missing scanners, unknown severities and partial coverage prevent a pass. A known blocking finding fails even when coverage is incomplete.'}</p></>}
    </section><section className="panel" aria-label="Security scanners"><div className="section-heading"><div><p className="eyebrow">BOUNDED TOOLCHAIN</p><h2>Scanner coverage</h2></div><span className="subtle-badge">{audit?.status ?? 'Ready'}</span></div>
      <div className="security-scanners">{scanners.map(scanner => { const result = audit?.scanners.find(row => row.scanner === scanner); return <article key={scanner}><div><strong>{scanner}</strong><StatusBadge value={result?.status ?? (availability?.scanners[scanner] ? 'Available' : 'Unavailable')} /></div>{result?.errors.map(note => <p className="muted text-xs mt-2" key={note}>{note}</p>)}</article> })}</div>
      {audit?.coverage.source_files != null && <p className="muted text-xs mt-3">Snapshot: {audit.coverage.source_files} source files · {audit.coverage.manifests?.length ?? 0} dependency manifests · {audit.coverage.partial ? 'Partial coverage' : 'Within snapshot bounds'}</p>}
      {!!audit?.coverage.excluded?.length && <details><summary>Coverage exclusions</summary><ul className="muted text-xs">{audit.coverage.excluded.map(note => <li key={note}>{note}</li>)}</ul></details>}
      {!!audit?.coverage.scope_exclusions?.length && <details><summary>Production scope exclusions</summary><p className="muted text-xs">Nested tests/fixtures, generated files and environments are outside this production scope. Select a fixture directory directly to audit it. Up to 40 excluded paths are listed.</p><ul className="muted text-xs">{audit.coverage.scope_exclusions.map(note => <li key={note}>{note}</li>)}</ul></details>}
    </section></div>
    {audit?.error && <div className="alert" role="alert">{audit.error}</div>}
    <section className="panel mt-5" aria-label="Security findings"><div className="section-heading"><div><p className="eyebrow">ACTUAL SCANNER FINDINGS</p><h2>Vulnerability &amp; source evidence</h2></div><span className="subtle-badge">{finished ? findings.length : '—'} findings</span></div>
      <div className="security-severities">{(['critical', 'high', 'medium', 'low', 'info', 'unknown'] as const).map(severity => <button className={`finding-summary finding-${severity}`} key={severity} aria-pressed={level === severity} onClick={() => setLevel(level === severity ? 'all' : severity)}><span>{severity}</span><strong>{finished ? findings.filter(f => f.severity === severity).length : '—'}</strong></button>)}</div>
      <div className="finding-filters mt-4"><div><label htmlFor="security-search">Search findings</label><input id="security-search" value={search} placeholder="ID, package, file or description" onChange={e => setSearch(e.target.value)} /></div><div><label htmlFor="security-severity">Severity filter</label><select id="security-severity" value={level} onChange={e => setLevel(e.target.value as SecurityLevel | 'all')}>{['all', 'critical', 'high', 'medium', 'low', 'info', 'unknown'].map(value => <option key={value} value={value}>{value}</option>)}</select></div><button className="button-secondary" onClick={() => { setLevel('all'); setSearch('') }}>Clear filters</button></div>
      {!visible.length ? <p className="empty-state">{running ? 'Scanners are collecting evidence. No clean result is implied.' : !audit ? 'Select an authorized project and run an audit.' : findings.length ? 'No findings match these filters.' : audit.gate.status === 'passed' ? 'No policy-blocking findings in this completed supported audit scope.' : 'No findings returned. An incomplete audit is not a clean scan.'}</p> : <div className="overflow-x-auto mt-4" tabIndex={0}><table><caption className="sr-only">Actual security findings with published scores and manual recommendations</caption><thead><tr><th>Severity / scanner</th><th>Vulnerability / rule</th><th>Package / installed</th><th>Patched version</th><th>Published CVSS</th><th>Source / evidence</th></tr></thead><tbody>{visible.map(f => <tr id={`security-finding-${f.id}`} key={f.id}>
        <td><StatusBadge value={f.severity} /><small className="block muted">{f.scanner}</small></td><td>{f.vulnerability_id}{!!f.aliases.length && <small className="block muted">{f.aliases.join(', ')}</small>}{f.url && <a className="text-button block" href={f.url} target="_blank" rel="noreferrer">Published advisory <ArrowRight size={12} /></a>}</td><td>{f.package ?? 'Source rule'}<small className="block muted">{f.installed_version ?? 'Not applicable'}</small></td><td>{f.patched_versions.join(', ') || 'Not provided'}</td><td>{f.cvss_score == null ? 'Unavailable' : f.cvss_score.toFixed(1)}{f.cvss_vector && <small className="block muted">{f.cvss_vector}</small>}</td><td className="anomaly-description"><strong>{f.file ?? 'File unavailable'}{f.line != null ? `:${f.line}` : ''}</strong><details className="mt-2"><summary>Impact &amp; manual remediation</summary><p>{f.description}</p><p className="muted mt-3">{f.manual_recommendation}</p></details></td>
      </tr>)}</tbody></table></div>}
      <p className="muted text-xs mt-3">CVSS is shown only when supplied by an advisory. Scanner severities are not CVSS scores. Static patterns indicate potential issues and require review.</p>
    </section>
    <section className="panel mt-5" aria-label="AI security remediation"><div className="section-heading"><div><p className="eyebrow">OPTIONAL EVIDENCE-LED REVIEW</p><h2>AI remediation recommendations</h2></div><StatusBadge value={audit?.ai.status ?? 'Not requested'} /></div>
      <p className="muted text-sm mt-3">{audit?.ai.error ?? audit?.ai.summary ?? 'Deterministic recommendations are available in each finding. Optional AI review never changes the security gate or applies fixes.'}</p>
      {audit?.ai.recommendations?.map((r, index) => <article className="security-recommendation" key={index}><StatusBadge value={r.priority} /><h3>{r.recommendation}</h3><p className="muted mt-2">{r.explanation}</p><p className="mt-2">Verify manually: {r.verification}</p><div className="flex flex-wrap gap-3 mt-2">{r.finding_ids.map(reference => <a className="text-button" href={`#security-finding-${reference}`} key={reference} onClick={() => { setLevel('all'); setSearch('') }}>Finding {reference.slice(0, 8)}</a>)}</div></article>)}
      {audit?.ai.findings_reviewed != null && <p className="muted text-xs mt-3">AI reviewed {audit.ai.findings_reviewed} of {audit.ai.total_findings} findings. {audit.ai.withheld ?? 0} unsupported recommendations withheld. AI text is a review suggestion, not verified remediation.</p>}
    </section>
    {audit?.comparison.baseline_id && <section className="panel mt-5" aria-label="Security re-scan comparison"><p className="eyebrow">VERIFY MANUAL CHANGES</p><h2>Re-scan comparison</h2><div className="session-strip">{(['not_observed', 'remaining', 'new', 'unverified'] as const).map(key => <div key={key}><span className="label">{key.replaceAll('_', ' ')}</span><strong>{audit.comparison[key]?.length ?? '—'}</strong></div>)}</div><p className="muted text-sm">{audit.comparison.limitation}</p></section>}
    <section className="panel mt-5" id="security-history" aria-label="Security audit history"><div className="section-heading"><h2>Audit history · {total}</h2><button className="button-secondary" onClick={() => setRefresh(value => value + 1)}>Refresh audit history</button></div>
      {!history.length ? <p className="empty-state">No security audits recorded yet.</p> : <div className="overflow-x-auto mt-4" tabIndex={0}><table><thead><tr><th>Project</th><th>Started</th><th>Audit</th><th>Gate</th><th>Findings</th><th>Details</th></tr></thead><tbody>{history.map(row => <tr key={row.id}><td>{row.project}</td><td>{new Date(row.started_at).toLocaleString()}</td><td><StatusBadge value={row.status} /></td><td><StatusBadge value={row.gate.status} /></td><td>{row.finding_count}</td><td><button className="text-button" disabled={busy || running} aria-label={`View security audit ${row.id}`} onClick={() => void view(row)}>View</button></td></tr>)}</tbody></table></div>}
      {total > 25 && <div className="flex gap-3 mt-4"><button className="button-secondary" disabled={!offset} onClick={() => setOffset(offset - 25)}>Previous audits</button><button className="button-secondary" disabled={offset + 25 >= total} onClick={() => setOffset(offset + 25)}>Older audits</button></div>}
    </section>
    <footer>Read-only project snapshots · Manual fixes only · Audit results describe a bounded point-in-time scope, not a guarantee of security.</footer>
  </PageLayout>
}
