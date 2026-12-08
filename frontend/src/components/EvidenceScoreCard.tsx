import type { ReactNode } from 'react'
import type { EvidenceScore } from '../services/investigationApi'
import { HelpTip } from './HelpTip'

export function EvidenceScoreCard({ title, score, icon, help, reference }: { title: string; score: EvidenceScore | null; icon?: ReactNode; help: string; reference?: string }) {
  return <article className="panel evidence-score">
    <div className="section-heading"><h3>{icon}{title}</h3><HelpTip label={title}>{help}</HelpTip></div>
    <p className="score-number">{score ? <>{score.value}<span>/100</span></> : <span className="score-unavailable">Not available</span>}</p>
    {score ? <div className="evidence-score-track" role="meter" aria-label={title} aria-valuemin={0} aria-valuemax={100} aria-valuenow={score.value}>
      <span style={{ width: `${score.value}%` }} /></div> : <p className="muted text-xs">No saved score. Unavailable is not zero.</p>}
    {!!score?.factors.length && <details className="mt-4 text-sm"><summary>How this score was calculated</summary>
      <dl className="score-factors mt-3">{score.factors.map(factor => <div key={factor.name}>
        <dt>{factor.name}<strong>{factor.earned} / {factor.possible}</strong></dt><dd>{factor.explanation}</dd>
      </div>)}</dl>{score.cap && <p className="muted text-xs mt-3">{score.cap}</p>}
    </details>}
    {reference && <p className="muted text-xs mt-2">Saved investigation [{reference}]</p>}
  </article>
}
