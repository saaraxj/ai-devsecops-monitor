import { useEffect, useState } from 'react'
import type { AnalysisMode } from '../services/analyticsApi'
import { REPORT_ACTIVE, reportApi, type ReportInfo } from '../services/reportApi'

export function ReportProgress({ mode, sessionId, onOpen }: {
  mode: AnalysisMode; sessionId: string; onOpen?: () => void
}) {
  const [report, setReport] = useState<ReportInfo>()
  const [error, setError] = useState(false)
  const [checked, setChecked] = useState(false)
  useEffect(() => {
    let disposed = false
    let attempts = 0
    let timer: ReturnType<typeof setTimeout>
    setReport(undefined); setError(false); setChecked(false)
    async function poll() {
      try {
        const page = await reportApi.history(mode, sessionId)
        if (disposed) return
        setReport(page.items[0]); setError(false); setChecked(true); attempts += 1
        if ((!page.items[0] && attempts < 3) || (page.items[0] && REPORT_ACTIVE.has(page.items[0].status))) timer = setTimeout(() => void poll(), 1200)
      } catch {
        if (!disposed) { setError(true); timer = setTimeout(() => void poll(), 3000) }
      }
    }
    void poll()
    return () => { disposed = true; clearTimeout(timer) }
  }, [mode, sessionId])
  return <section className="panel mt-5" aria-label="Automatic report">
    <div className="flex gap-3 items-center flex-wrap"><strong className="text-sm">Report: {error ? 'status unavailable' : report?.status ?? (checked ? 'not queued' : 'checking')}</strong>
      <button className="text-button" onClick={onOpen}>View reports for this capture</button>
      {report?.artifacts.some(item => item.kind === 'pdf') && <a className="text-button" href={reportApi.pdf(report.id)}>Download PDF report</a>}
    </div>
    <p className="muted text-xs mt-2">{report?.error ?? (report?.status === 'completed'
      ? 'The report snapshot is ready. Regenerate to include newer investigation findings.'
      : checked && !report ? 'No automatic report is queued. Open Reports to generate one manually.'
      : 'Capture is saved. Reports wait for analytics and bounded AI; monitoring can continue independently.')}</p>
  </section>
}
