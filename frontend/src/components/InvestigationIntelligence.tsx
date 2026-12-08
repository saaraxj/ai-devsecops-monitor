import { Activity, Database, Fingerprint } from 'lucide-react'
import type { EvidenceScore, InvestigationIntelligence as Intelligence } from '../services/investigationApi'
import { HelpTip } from './HelpTip'

function ScoreCard({ title, score, icon, help }: { title: string; score: EvidenceScore; icon: React.ReactNode; help: string }) {
  return <article className="panel evidence-score">
    <div className="section-heading"><h3>{icon}{title}</h3><HelpTip label={title}>{help}</HelpTip></div>
    <p className="score-number">{score.value}<span>/100</span></p>
    <div className="evidence-score-track" role="meter" aria-label={title} aria-valuemin={0} aria-valuemax={100} aria-valuenow={score.value}>
      <span style={{ width: `${score.value}%` }} /></div>
    <details className="mt-4 text-sm"><summary>How this score was calculated</summary>
      <dl className="score-factors mt-3">{score.factors.map(factor => <div key={factor.name}>
        <dt>{factor.name}<strong>{factor.earned} / {factor.possible}</strong></dt><dd>{factor.explanation}</dd>
      </div>)}</dl>{score.cap && <p className="muted text-xs mt-3">{score.cap}</p>}
    </details>
  </article>
}

export default function InvestigationIntelligence({ value }: { value: Intelligence }) {
  const profile = value.profile
  const stopped = profile.stopped_at ? Date.parse(profile.stopped_at) : NaN
  const historical = !Number.isFinite(stopped) || Date.now() - stopped > 300_000
  return <section className="mt-6" aria-labelledby="evidence-intelligence-heading">
    <div className="section-heading"><div><p className="eyebrow">CAPTURE INTELLIGENCE</p><h2 id="evidence-intelligence-heading">What the evidence can tell us</h2></div>
      <span className="subtle-badge">{historical ? 'Historical capture' : 'Recent capture'} · v{value.version}</span></div>
    <p className="muted text-sm mt-2">{value.score_disclosure}</p>
    <div className="intelligence-grid mt-4">
      <ScoreCard title="Data Quality Score" score={value.scores.data_quality} icon={<Database size={17} />} help="How much usable evidence was captured: sample depth, metric availability, time coverage and completion." />
      <ScoreCard title="Behavioural Interpretation Confidence" score={value.scores.behavioural_confidence} icon={<Activity size={17} />} help="Support for describing behavior within this window, including normal or stable work. It does not measure the probability of a cause." />
      <ScoreCard title="Root Cause Evidence Score" score={value.scores.root_cause_evidence} icon={<Fingerprint size={17} />} help="Evidence available for investigating causes. Correlations and outliers are clues. Without causal verification this score cannot reach 100." />
    </div>
    <section className="panel mt-4"><h3>Workload &amp; capture scope</h3>
      {profile.sample_count == null ? <p className="muted text-sm mt-2">Full-window measurements unavailable; review tool failures below.</p> : <p className="muted text-sm mt-2">{profile.sample_count} stored samples · {(profile.covered_seconds ?? 0).toFixed(1)}s covered of {(profile.duration_seconds ?? 0).toFixed(1)}s · {profile.gap_count ?? 0} gaps</p>}
      <p className="muted text-xs mt-2">{profile.started_at ? new Date(profile.started_at).toLocaleString() : 'Capture time unavailable'} → {profile.stopped_at ? new Date(profile.stopped_at).toLocaleString() : 'End time unavailable'}. Scores describe this window at investigation time, not the current computer.</p>
      <p className="text-sm mt-3">{value.workload_context || 'No workload context provided.'}</p>
      <p className="muted text-xs mt-1">{value.workload_context_status}</p>
    </section>
    <div className="intelligence-grid intelligence-grid-two mt-4">
      <section className="panel"><h3>Temporal behavior &amp; relationships</h3>
        {!profile.patterns?.length && <p className="muted text-sm mt-3">No specific temporal pattern established. This can represent steady work or insufficient evidence; review coverage.</p>}
        <ul className="space-y-3 text-sm mt-3">{profile.patterns?.map(pattern => <li key={pattern.kind}><span className="subtle-badge">{pattern.kind.replaceAll('_', ' ')}</span><p className="mt-2">{pattern.text}</p></li>)}</ul>
        {profile.relationships?.map(item => <p className="text-sm mt-3" key={item.id}>{item.text}</p>)}
        <details className="mt-4 text-sm"><summary>Full-window measurement facts</summary><dl className="score-factors mt-3">
          {profile.facts?.map(fact => <div key={fact.id} id={`fact-${fact.id}`}><dt>{fact.id}</dt><dd>{fact.text}</dd></div>)}</dl></details>
      </section>
      <section className="panel"><h3>Evidence-led next steps</h3><p className="muted text-xs mt-2">Backend suggestions from measured patterns and saved findings. These do not execute actions.</p>
        <ol className="space-y-5 mt-4">{value.recommendations.map((item, index) => <li key={index}>
          <div className="flex items-center gap-2"><span className="subtle-badge">{item.priority} priority</span><h4 className="text-sm font-semibold">{item.text}</h4></div>
          <p className="text-sm mt-2">{item.reasoning}</p><p className="muted text-sm mt-1">Expected benefit: {item.expected_benefit}</p>
          <details className="text-sm mt-2"><summary>How to verify</summary><ol className="list-decimal pl-5 mt-2">{item.verification_steps.map(step => <li key={step}>{step}</li>)}</ol></details>
        </li>)}</ol>
      </section>
    </div>
    <section className="panel mt-4"><h3>Isolation Forest · baseline comparisons</h3>
      <p className="muted text-xs mt-2">Deviations from the model's fitted baseline statistics explain what differed. They are not feature importance, probabilities or confirmed causes.</p>
      {!value.baseline_explanations.length && <p className="muted text-sm mt-3">No baseline comparison is available for the returned anomaly evidence.</p>}
      {value.baseline_explanations.map(item => <details className="mt-4 text-sm" key={item.anomaly_id}><summary>Outlier {item.anomaly_id.slice(0, 8)} · {item.available ? `${item.training_rows ?? 'Unknown'} training rows` : 'Statistics unavailable'}</summary>
        {!item.available ? <p className="muted mt-2">{item.reason ?? 'Baseline statistics or measured feature values unavailable.'}</p> : <>
          <p className="muted mt-2">Original model {item.model_id?.slice(0, 8)} · {item.at ? new Date(item.at).toLocaleString() : 'Time unavailable'}</p>
          <div className="overflow-x-auto mt-3"><table><thead><tr><th>Feature</th><th>Observed</th><th>Baseline mean</th><th>Scale</th><th>Standardized deviation</th></tr></thead>
            <tbody>{item.deviations?.map(d => <tr key={d.feature}><td>{d.feature}{d.imputed_elsewhere_in_episode && <span className="muted block text-xs">Imputed elsewhere in episode</span>}</td><td>{d.observed.toLocaleString()}</td><td>{d.baseline_mean.toLocaleString()}</td><td>{d.baseline_scale.toLocaleString()}</td><td>{d.standardized_deviation.toFixed(2)}</td></tr>)}</tbody></table></div>
          <p className="muted text-xs mt-3">{item.limitations}</p></>}
      </details>)}
    </section>
    {!!value.withheld_claims.length && <section className="panel mt-4"><h3>Unsupported AI claims withheld · {value.withheld_claims.length}</h3><p className="muted text-xs mt-2">Failed checks exclude these claims from findings, ranking and report conclusions. Their original text remains here for audit.</p>
      <details className="text-sm mt-3"><summary>Review withheld claims</summary>{value.withheld_claims.map((item, index) => <div className="mt-3" key={index}><p>{item.text}</p><ul className="list-disc pl-5 mt-2">{item.issues.map(issue => <li key={issue}>{issue}</li>)}</ul></div>)}</details></section>}
    <section className="panel mt-4"><h3>Evidence limits &amp; diagnostic timing</h3><ul className="text-sm list-disc pl-5 space-y-2 mt-3">{value.limitations.map(item => <li key={item}>{item}</li>)}</ul>
      {!!value.unavailable_diagnostics.length && <ul className="text-sm mt-3 space-y-1">{value.unavailable_diagnostics.map((item, index) => <li key={index}>{item.tool.replaceAll('_', ' ')} · {item.status} · {item.error?.replaceAll('_', ' ')}</li>)}</ul>}
      {!!value.diagnostic_alignment.length && <details className="mt-3 text-sm"><summary>Time-aligned log excerpts · {value.diagnostic_alignment.length}</summary>
        <p className="muted text-xs mt-2">Timestamp overlap alone does not establish relevance or cause.</p>{value.diagnostic_alignment.map((item, index) => <blockquote className="evidence-json mt-2" key={index}>{item.excerpt}<a className="text-button block mt-1" href={`#tool-${item.evidence_id.replace('tool:', '')}`}>View source</a></blockquote>)}</details>}
    </section>
  </section>
}
