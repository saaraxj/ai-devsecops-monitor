import { useState } from 'react'
import DevSecOpsDashboard from './pages/DevSecOpsDashboard'
import HomeDashboard from './pages/HomeDashboard'
import type { HomeFinding, HomeSession } from './services/homeApi'
import type { Session } from './services/api'
import type { SystemSession } from './services/systemApi'
import { AppShell } from './components/AppShell'
import type { MonitoringMode } from './components/Sidebar'
import Dashboard from './pages/Dashboard'
import SystemDashboard from './pages/SystemDashboard'
import AnalyticsDashboard from './pages/AnalyticsDashboard'
import ReportsDashboard from './pages/ReportsDashboard'
import SettingsDashboard from './pages/SettingsDashboard'
import InvestigationDashboard from './pages/InvestigationDashboard'

export default function App() {
  const [mode, setMode] = useState<MonitoringMode>('home')
  const [processSelection, setProcessSelection] = useState<Session>()
  const [systemSelection, setSystemSelection] = useState<SystemSession>()
  const [analysisSelection, setAnalysisSelection] = useState<{ mode: 'process' | 'system'; sessionId: string }>()
  const [reportSelection, setReportSelection] = useState<{ mode: 'process' | 'system'; sessionId: string; reportId?: string }>()
  function openReport(mode: 'process' | 'system', sessionId: string, reportId?: string) {
    setReportSelection({ mode, sessionId, reportId }); setMode('reports')
  }
  function openSession(item: HomeSession) {
    if (item.mode === 'process') setProcessSelection(item.session)
    else setSystemSelection(item.session)
    setMode(item.mode)
  }
  function openFinding(item: HomeFinding) {
    setAnalysisSelection({ mode: item.mode, sessionId: item.sessionId }); setMode('anomalies')
  }
  // Keep mounted views so switching modes does not reset an active capture.
  return <AppShell mode={mode} onModeChange={setMode}>
    {mode === 'home' && <HomeDashboard onModeChange={setMode} onOpenSession={openSession} onOpenFinding={openFinding}
      onOpenReport={report => openReport(report.mode, report.session_id, report.id)} />}
    <div hidden={mode !== 'process'}><Dashboard initialSession={processSelection} onModeChange={setMode} onOpenReport={sessionId => openReport('process', sessionId)} /></div>
    <div hidden={mode !== 'system'}><SystemDashboard initialSession={systemSelection} onModeChange={setMode} onOpenReport={sessionId => openReport('system', sessionId)} /></div>
    {(mode === 'analytics' || mode === 'anomalies') && <AnalyticsDashboard initialSelection={analysisSelection} view={mode} onModeChange={setMode} />}
    {mode === 'devsecops' && <DevSecOpsDashboard onModeChange={setMode} />}
    {mode === 'reports' && <ReportsDashboard onModeChange={setMode} initialSelection={reportSelection} />}
    {mode === 'settings' && <SettingsDashboard onModeChange={setMode} />}
    {mode === 'investigation' && <InvestigationDashboard onModeChange={setMode} />}
  </AppShell>
}
