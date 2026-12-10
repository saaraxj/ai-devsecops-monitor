import type { ReportPreview, ReadableReport } from '../services/reportApi'
import { reportApi } from '../services/reportApi'
import { EvidenceScoreCard } from './EvidenceScoreCard'

export function ReportDocument({ preview }: { preview: ReportPreview }) {
  const { report, snapshot } = preview
  const document: ReadableReport | undefined = preview.presentation ?? snapshot.presentation
  return <article className="report-document" aria-label="Report preview">
    {(preview.legacy_layout || (document && document.schema_version < 4)) && <p className="report-legacy-notice">{preview.legacy_layout ? 'This preview presents the saved evidence in the new layout. ' : 'This saved report uses an earlier presentation layout. '}The downloaded PDF keeps its original layout; Regenerate creates a new PDF version.</p>}
    {document ? <>
      <header className="report-document-header">
        <p className="eyebrow">APPMONITOR AI · SAVED SESSION EVIDENCE</p>
        <h2>{document.title}</h2><p className="mt-2">{document.subtitle}</p>
        <p className="muted text-xs mt-2">Generated {document.generated_at}</p>
      </header>
      <nav className="report-contents" aria-label="Report contents">{document.sections.map(part =>
        <a key={part.number} href={'#report-section-' + part.number}>{part.number}. {part.title}</a>)}</nav>
      {document.sections.map(part => <section className="panel report-chapter mt-5" id={'report-section-' + part.number} key={part.number} aria-label={part.title}>
        <h2><span className="report-chapter-number">{String(part.number).padStart(2, '0')}</span>{part.title}</h2>
        {!!part.scores?.length && <div className="intelligence-grid report-scores mt-4">{part.scores.map(score => <EvidenceScoreCard key={score.key} title={score.label}
          score={score.value === null ? null : { value: score.value, factors: score.factors, cap: score.cap }} reference={score.reference} help={score.detail} />)}</div>}
        {!!part.cards.length && <div className="report-kpis">{part.cards.map(card =>
          <div className="report-kpi" key={card.label}><p>{card.label}</p><strong>{card.value}</strong>
            <small>{card.detail} <span>[{card.reference}]</span></small></div>)}</div>}
        {part.paragraphs.map((paragraph, index) => <p className="report-prose" key={index}>{paragraph}</p>)}
        {part.tables.filter(table => table.rows.length).map((table, index) =>
          <div className="report-table" key={index}><h3>{table.title}</h3>{table.note && <p className="muted text-sm mt-2">{table.note}</p>}<div tabIndex={0} className="overflow-x-auto"><table>
            <thead><tr>{table.columns.map((column, i) => <th key={i} scope="col">{column}</th>)}</tr></thead>
            <tbody>{table.rows.map((row, r) => <tr key={r}>{row.map((cell, c) => <td key={c}>{table.title === 'Prioritized actions' && c === 0
                ? <span className={`report-badge priority-${cell.split(' · ')[1]}`}>{cell}</span> : cell}</td>)}</tr>)}</tbody>
          </table></div></div>)}
        {part.graphs.map(graph => <figure className="report-graph" key={graph.name}>
          <h3>{graph.title} <span className="muted text-xs">[{graph.reference}]</span></h3>
          <p className="muted text-xs">{graph.scope}</p>
          {report.artifacts.some(item => item.kind === 'figure' && item.name === graph.name)
            ? <img className="report-figure" src={reportApi.figure(report.id, graph.name)}
                alt={graph.title + ' report graph with anomaly markers'} width={900} height={260} loading="lazy" />
            : <p className="muted">Graph artifact unavailable in this saved version.</p>}
          <figcaption>{graph.caption}</figcaption>
        </figure>)}
        {(part.title === 'Performance Trends and Anomaly Timeline' || part.title === 'Performance & Event Timeline' || part.title === 'Performance Analysis with Graphs') && !part.graphs.length && <p className="report-prose">No numeric samples are available for graphs.</p>}
        {part.items.map((item, index) => <div className="report-finding" key={index}>
          <div className="report-finding-heading"><h3>{item.title}</h3>{item.badge && <span className={`report-badge ${item.priority ? `priority-${item.priority}` : ''}`}>{item.badge}</span>}
            {item.reference && <span className="muted text-xs">[{item.reference}]</span>}</div>
          <p className="report-prose">{item.text}</p>
          {item.detail && <p className="muted text-sm">{item.detail}</p>}
          {item.reasoning && <p className="report-prose"><strong>Reasoning: </strong>{item.reasoning}</p>}
          {item.expected_benefit && <p className="report-prose"><strong>Expected benefit: </strong>{item.expected_benefit}</p>}
          {item.impact && <p className="muted text-sm mt-2">{item.impact}</p>}
          {(['supporting', 'contradictory'] as const).map(key => item[key]?.length ? <div className="claim-support mt-3" key={key}><h4>{key === 'supporting' ? 'Supporting evidence' : 'Contradictory evidence'}</h4>
            <ul className="text-sm mt-2 space-y-2">{item[key]!.map((fact, i) => <li key={i}>{fact.text} [{fact.reference}]</li>)}</ul></div> : item.kind === 'ai_hypothesis' && <p className="muted text-xs mt-2" key={key}>{key === 'supporting' ? 'Supporting evidence' : 'Contradictory evidence'}: not cited; absence is not confirmation.</p>)}
          {!!item.uncertainties?.length && <ul className="text-sm list-disc pl-5 mt-3">{item.uncertainties.map((value, i) => <li key={i}>Uncertainty: {value}</li>)}</ul>}
          {!!item.verification_steps?.length && <details className="mt-3 text-sm"><summary>Verification steps</summary><ol className="list-decimal pl-5 mt-2">{item.verification_steps.map((value, i) => <li key={i}>{value}</li>)}</ol></details>}
          {item.significance && <p className="report-prose"><strong>Why it matters: </strong>{item.significance}</p>}
          {!!item.evidence?.length && <div tabIndex={0} className="overflow-x-auto"><table><thead><tr><th>Measured evidence</th><th>Recorded value</th></tr></thead>
            <tbody>{item.evidence.map(([key, value], i) => <tr key={i}><td>{key}</td><td>{value}</td></tr>)}</tbody></table></div>}
        </div>)}
        {(part.title === 'Technical Appendix' || part.title === 'Key Statistics and Diagnostic Limitations') && <TechnicalEvidence preview={preview} />}
      </section>)}
    </> : <section className="panel mt-5">
      <h2>Saved report evidence</h2><p className="report-prose">Readable presentation was not returned by the backend. Upgrade the backend and regenerate to produce the redesigned PDF. Existing artifacts remain available.</p>
      {snapshot.anomalies.items.map(item => <p className="report-prose" key={item.id}>{item.explanation}</p>)}
      {snapshot.investigation.reason && <p className="report-prose">{snapshot.investigation.reason}</p>}
      {snapshot.limitations.map((item, index) => <p className="report-prose" key={index}>{item}</p>)}
      {report.artifacts.filter(item => item.kind === 'figure').map(item =>
        <img key={item.id} className="report-figure" src={reportApi.figure(report.id, item.name)} alt={item.name.replaceAll('_', ' ') + ' report graph with anomaly markers'} />)}
      <TechnicalEvidence preview={preview} />
    </section>}
  </article>
}

function TechnicalEvidence({ preview }: { preview: ReportPreview }) {
  const { snapshot } = preview
  return <details className="report-technical">
    <summary>Detailed technical evidence · redacted saved records</summary>
    <p className="muted text-sm mt-3">Original identifiers, model metadata, thresholds and bounded tool records. These source records are distinct from AI interpretations.</p>
    <h3 className="mt-4">Report and session provenance</h3>
    <pre tabIndex={0} className="evidence-json mt-2">{JSON.stringify({ report: preview.report, session: snapshot.session, summary: snapshot.summary, analysis: snapshot.analysis, references: (preview.presentation ?? snapshot.presentation)?.references }, null, 2)}</pre>
    <h3 className="mt-4">Original anomaly evidence</h3>
    <pre tabIndex={0} className="evidence-json mt-2">{JSON.stringify(snapshot.anomalies, null, 2)}</pre>
    <h3 className="mt-4">Original investigation, tool evidence and approvals</h3>
    <pre tabIndex={0} className="evidence-json mt-2">{JSON.stringify(snapshot.investigation, null, 2)}</pre>
  </details>
}
