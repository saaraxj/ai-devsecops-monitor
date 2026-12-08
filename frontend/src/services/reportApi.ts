import axios from 'axios'
import type { Analysis, AnalysisMode, Anomaly } from './analyticsApi'
import type { AgentClaim, AgentToolCall, Approval, EvidenceScore, InvestigationIntelligence } from './investigationApi'

export interface ReportAvailability {
  automatic: boolean; new_ai_investigations: boolean; reason: string | null
  artifact_storage: string; analysis_wait_seconds: number; investigation_wait_seconds: number
}

export const REPORT_ACTIVE = new Set(['queued', 'waiting_for_analysis', 'waiting_for_investigation', 'generating'])
export interface ReportInfo {
  id: string; mode: AnalysisMode; session_id: string; version: number; status: string
  created_at: string; completed_at: string | null; error: string | null; investigation_id: string | null
  artifacts: { id: string; kind: string; name: string; bytes: number; sha256: string }[]
}
export interface ReadableReport {
  schema_version: number; title: string; subtitle: string; generated_at: string
  references: { ref: string; id: string; type: string; description: string }[]
  sections: {
    number: number; title: string; paragraphs: string[]
    scores?: (Omit<EvidenceScore, 'value'> & { key: string; label: string; value: number | null; detail: string; reference: string })[]
    cards: { label: string; value: string; detail: string; reference: string }[]
    tables: { title: string; note?: string; columns: string[]; rows: string[][] }[]
    graphs: { name: string; title: string; reference: string; scope: string; caption: string }[]
    items: { title: string; text: string; detail?: string; badge?: string; reference?: string; significance?: string; evidence?: string[][]; kind?: string; priority?: string; reasoning?: string; expected_benefit?: string; impact?: string; verification_steps?: string[]; uncertainties?: string[]; supporting?: { text: string; reference: string }[]; contradictory?: { text: string; reference: string }[] }[]
  }[]
}
export interface ReportPreview {
  presentation?: ReadableReport
  legacy_layout?: boolean
  report: ReportInfo
  snapshot: {
    presentation?: ReadableReport
    mode: AnalysisMode; generated_at: string; session: Record<string, unknown>; summary: Analysis['summary']
    analysis: { status: string; ml_status: Record<string, unknown>; config: Record<string, unknown>; error?: string | null }
    anomalies: { items: Anomaly[]; total: number; limit: number }
    latest_metrics: Record<string, unknown>; storage: Record<string, unknown>[]; limitations: string[]
    investigation: {
      id?: string; status: string; reason?: string; model?: string
      conclusion?: { observations?: AgentClaim[]; hypotheses?: AgentClaim[]; recommendations?: AgentClaim[]; uncertainties?: string[]; intelligence?: InvestigationIntelligence }
      tools?: AgentToolCall[]; approval?: Approval | null; verification?: Record<string, unknown>
    }
  }
}

const client = axios.create({ timeout: 15000 })
function record(value: unknown): value is Record<string, unknown> { return value !== null && typeof value === 'object' }
function report(value: unknown): ReportInfo {
  if (!record(value) || typeof value.id !== 'string' || typeof value.status !== 'string' || !Array.isArray(value.artifacts)) throw new Error('Invalid report response.')
  return value as unknown as ReportInfo
}
export const reportApi = {
  status: async (): Promise<ReportAvailability> => {
    const { data } = await client.get('/api/reports/status')
    if (!record(data) || typeof data.automatic !== 'boolean' || typeof data.new_ai_investigations !== 'boolean') throw new Error('Report configuration unavailable.')
    return data as unknown as ReportAvailability
  },
  history: async (mode: AnalysisMode, session_id?: string, offset = 0): Promise<{ items: ReportInfo[]; total: number }> => {
    const { data } = await client.get('/api/reports', { params: { mode, session_id, offset, limit: 25 } })
    if (!record(data) || !Array.isArray(data.items) || typeof data.total !== 'number') throw new Error('Report history unavailable.')
    return { items: data.items.map(report), total: data.total }
  },
  get: async (id: string) => report((await client.get('/api/reports/' + encodeURIComponent(id))).data),
  generate: async (mode: AnalysisMode, session_id: string, regenerate: boolean, use_ai: boolean) =>
    report((await client.post('/api/reports', { mode, session_id, regenerate, use_ai })).data),
  preview: async (id: string): Promise<ReportPreview> => {
    const { data } = await client.get('/api/reports/' + encodeURIComponent(id) + '/preview')
    if (!record(data) || !record(data.snapshot)) throw new Error('Report preview unavailable.')
    report(data.report)
    return data as unknown as ReportPreview
  },
  pdf: (id: string) => '/api/reports/' + encodeURIComponent(id) + '/pdf',
  csv: (id: string) => '/api/reports/' + encodeURIComponent(id) + '/csv',
  figure: (id: string, name: string) => '/api/reports/' + encodeURIComponent(id) + '/figures/' + encodeURIComponent(name),
}
