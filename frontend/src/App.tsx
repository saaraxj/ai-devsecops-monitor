import { useState } from 'react'
import type { MonitoringMode } from './components/Sidebar'
import Dashboard from './pages/Dashboard'
import SystemDashboard from './pages/SystemDashboard'
import AnalyticsDashboard from './pages/AnalyticsDashboard'
import InvestigationDashboard from './pages/InvestigationDashboard'

export default function App() {
  const [mode, setMode] = useState<MonitoringMode>('process')
  // Keep mounted views so switching modes does not reset an active capture.
  return <>
    <div hidden={mode !== 'process'}><Dashboard onModeChange={setMode} /></div>
    <div hidden={mode !== 'system'}><SystemDashboard onModeChange={setMode} /></div>
    {(mode === 'analytics' || mode === 'anomalies') && <AnalyticsDashboard view={mode} onModeChange={setMode} />}
    {mode === 'investigation' && <InvestigationDashboard onModeChange={setMode} />}
  </>
}
