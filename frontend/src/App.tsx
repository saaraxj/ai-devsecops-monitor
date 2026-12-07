import { useState } from 'react'
import { AppShell } from './components/AppShell'
import type { MonitoringMode } from './components/Sidebar'
import Dashboard from './pages/Dashboard'
import SystemDashboard from './pages/SystemDashboard'
import AnalyticsDashboard from './pages/AnalyticsDashboard'
import ReportsDashboard from './pages/ReportsDashboard'
import SettingsDashboard from './pages/SettingsDashboard'
import InvestigationDashboard from './pages/InvestigationDashboard'

export default function App() {
  const [mode, setMode] = useState<MonitoringMode>('process')
  const [reportSelection, setReportSelection] = useState<{ mode: 'process' | 'system'; sessionId: string }>()
  function openReport(mode: 'process' | 'system', sessionId: string) {
    setReportSelection({ mode, sessionId }); setMode('reports')
  }
  // Keep mounted views so switching modes does not reset an active capture.
  return <AppShell mode={mode} onModeChange={setMode}>
    <div hidden={mode !== 'process'}><Dashboard onModeChange={setMode} onOpenReport={sessionId => openReport('process', sessionId)} /></div>
    <div hidden={mode !== 'system'}><SystemDashboard onModeChange={setMode} onOpenReport={sessionId => openReport('system', sessionId)} /></div>
    {(mode === 'analytics' || mode === 'anomalies') && <AnalyticsDashboard view={mode} onModeChange={setMode} />}
    {mode === 'reports' && <ReportsDashboard onModeChange={setMode} initialSelection={reportSelection} />}
    {mode === 'settings' && <SettingsDashboard onModeChange={setMode} />}
    {mode === 'investigation' && <InvestigationDashboard onModeChange={setMode} />}
  </AppShell>
}
