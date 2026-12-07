import axios from 'axios'
import { api, errorMessage, type Session } from './api'
import { systemApi, type Storage, type SystemSession } from './systemApi'
import { analyticsApi, type AnalysisMode, type Anomaly } from './analyticsApi'
import { reportApi, type ReportInfo } from './reportApi'

export type HomeSession = { mode: 'process'; session: Session } | { mode: 'system'; session: SystemSession }
export interface HomeSnapshot {
  scope: 'system-wide'; timestamp: string; storage_timestamp: string; interval_seconds: number | null
  cpu_percent: number | null; ram_percent: number | null; ram_used_bytes: number | null; ram_total_bytes: number | null
  upload_bytes_per_second: number | null; download_bytes_per_second: number | null
  storage: Storage[]; warnings: string[]; active_process_sessions: Session[]; active_system_sessions: SystemSession[]
}
export interface HomeFinding { mode: AnalysisMode; sessionId: string; anomaly: Anomaly }
export interface HomeActivity { sessions: HomeSession[]; reports: ReportInfo[]; findings: HomeFinding[]; notices: string[]; checkedCaptures: number; loadedAt: string }
const client = axios.create({ timeout: 10000 })
export const homeApi = {
  snapshot: async (signal?: AbortSignal): Promise<HomeSnapshot> => {
    try {
      const { data } = await client.get('/api/home/snapshot', { signal })
      if (!data || data.scope !== 'system-wide' || !Number.isFinite(Date.parse(data.timestamp))
        || !Array.isArray(data.storage) || !Array.isArray(data.warnings)
        || !Array.isArray(data.active_process_sessions) || !Array.isArray(data.active_system_sessions)
        || ['cpu_percent', 'ram_percent', 'upload_bytes_per_second', 'download_bytes_per_second'].some(key => data[key] !== null && !Number.isFinite(data[key]))) {
        throw new Error('Home received an unexpected response. Check the updated backend.')
      }
      return data
    } catch (cause) {
      if (axios.isAxiosError(cause) && cause.response?.status === 404) throw new Error('Home snapshots are unavailable. Restart the updated backend.')
      throw cause
    }
  },
  activity: async (): Promise<HomeActivity> => {
    const notices: string[] = []
    const results = await Promise.allSettled([api.sessions(), systemApi.sessions(), reportApi.history('process'), reportApi.history('system')])
    const [process, system, processReports, systemReports] = results
    results.forEach((result, index) => { if (result.status === 'rejected') notices.push(`${['Application history', 'System history', 'Application reports', 'System reports'][index]}: ${errorMessage(result.reason)}`) })
    const sessions: HomeSession[] = [
      ...(process.status === 'fulfilled' ? process.value.items.map(session => ({ mode: 'process' as const, session })) : []),
      ...(system.status === 'fulfilled' ? system.value.items.map(session => ({ mode: 'system' as const, session })) : []),
    ].sort((a, b) => Date.parse(b.session.started_at) - Date.parse(a.session.started_at))
    const reports = [
      ...(processReports.status === 'fulfilled' ? processReports.value.items : []),
      ...(systemReports.status === 'fulfilled' ? systemReports.value.items : []),
    ].sort((a, b) => Date.parse(b.created_at) - Date.parse(a.created_at))
    const completed = sessions.filter(item => item.session.state !== 'running').slice(0, 4)
    const findingPages = await Promise.allSettled(completed.map(async item => {
      const page = await analyticsApi.anomalies(item.mode, item.session.id, 0)
      return page.items.map(anomaly => ({ mode: item.mode, sessionId: item.session.id, anomaly }))
    }))
    const findings = findingPages.flatMap(result => {
      if (result.status === 'fulfilled') return result.value
      notices.push('Some historical anomaly findings could not be loaded.')
      return []
    }).sort((a, b) => Date.parse(b.anomaly.timestamp) - Date.parse(a.anomaly.timestamp))
    return { sessions, reports, findings, notices: [...new Set(notices)], checkedCaptures: completed.length, loadedAt: new Date().toISOString() }
  },
}
