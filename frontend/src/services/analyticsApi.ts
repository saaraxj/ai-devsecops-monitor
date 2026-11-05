import axios from 'axios'
import { errorMessage } from './api'

export function analyticsError(cause: unknown): string {
  if (axios.isAxiosError(cause) && Array.isArray(cause.response?.data?.detail)) {
    return cause.response.data.detail.map((item: { loc: string[]; msg: string }) =>
      `${item.loc.join('.')}: ${item.msg}`).join('; ')
  }
  return errorMessage(cause)
}

export type AnalysisMode = 'process' | 'system'
export interface HistoricalSession { id: string; process_name?: string; started_at: string; state: string }
export interface MetricStatistics {
  unit: string; scope: string; count: number; missing: number
  mean: number | null; min: number | null; max: number | null; p95: number | null
  peak_at: string | null; time_weighted_mean: number | null; covered_seconds: number
  net_change: number | null; growth_per_second: number | null; trend: string
}
export interface Analysis {
  status: string; error: string | null; generated_at: string | null; config: Record<string, number>
  summary: {
    mode?: AnalysisMode; sample_count?: number; duration_seconds?: number; observed_seconds?: number
    sampling?: { configured_seconds: number; min_seconds: number | null; max_seconds: number | null; mean_seconds: number | null; gap_count: number }
    metrics?: Record<string, MetricStatistics>; counter_totals?: Record<string, unknown>; caveats?: string[]
    moving_window_seconds?: number; moving_average_method?: string
    series?: { timestamp: string; [key: string]: string | number | null }[]; series_downsampled?: boolean
  }
  ml_status: { ready?: boolean; inference?: string; reason?: string; scored_rows?: number; skipped_rows?: number }
}
export interface Anomaly {
  id: string; timestamp: string; ended_at: string; kind: string; metrics: string[]
  method: string; severity: string; explanation: string; ml_score: number | null
  evidence: Record<string, unknown>
}
export interface ModelStatus {
  mode: AnalysisMode; ready: boolean; model_id: string | null; reason: string | null
  metadata: { features: string[]; training_rows: number; baseline_sessions: { id: string }[]; contamination: number; seed: number } | null
  training: { status: string; error: string | null; model_id: string | null } | null
}

const client = axios.create({ timeout: 15000 })
const prefix = (mode: AnalysisMode) => mode === 'process' ? '/api/sessions' : '/api/system/sessions'
function object(data: unknown): data is Record<string, unknown> {
  return data !== null && typeof data === 'object'
}
export const analyticsApi = {
  sessions: async (mode: AnalysisMode, offset: number) => {
    const { data } = await client.get(`${prefix(mode)}?offset=${offset}&limit=50`)
    if (!object(data) || !Array.isArray(data.items) || typeof data.total !== 'number') throw new Error('Invalid session history response')
    return data as unknown as { items: HistoricalSession[]; total: number }
  },
  report: async (mode: AnalysisMode, id: string): Promise<Analysis> => {
    const { data } = await client.get(`${prefix(mode)}/${id}/analytics`)
    if (!object(data) || typeof data.status !== 'string' || !object(data.summary)) throw new Error('Invalid analytics response')
    return data as unknown as Analysis
  },
  anomalies: async (mode: AnalysisMode, id: string, offset: number) => {
    const { data } = await client.get(`${prefix(mode)}/${id}/anomalies?offset=${offset}&limit=100`)
    if (!object(data) || !Array.isArray(data.items)) throw new Error('Invalid anomaly response')
    return data as unknown as { items: Anomaly[]; total: number }
  },
  analyze: async (mode: AnalysisMode, id: string, config: Record<string, number>) =>
    (await client.post(`${prefix(mode)}/${id}/analyze`, config)).data,
  model: async (mode: AnalysisMode): Promise<ModelStatus> => {
    const { data } = await client.get(`/api/analytics/models/${mode}`)
    if (!object(data) || typeof data.ready !== 'boolean') throw new Error('Invalid model status response')
    return data as unknown as ModelStatus
  },
  train: async (mode: AnalysisMode, ids: string[]) => (await client.post(`/api/analytics/models/${mode}/train`, {
    session_ids: ids, confirm_normal: true, contamination: 0.05, seed: 42,
  })).data,
}
