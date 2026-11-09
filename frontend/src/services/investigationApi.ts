import axios from 'axios'
import type { AnalysisMode } from './analyticsApi'

export interface AgentAvailability {
  configured: boolean; model: string; reason: string | null
  capabilities: { logs: string[]; projects: string[]; bandit_available: boolean; semgrep_available: boolean; actions: string[] }
  limits: { rounds: number; tool_calls: number; seconds: number }
}
export interface AgentClaim { text: string; evidence_ids: string[]; confidence?: string }
export interface Approval {
  id: string; status: string; decision: string | null; expires_at: string
  proposal: { action: string; arguments: { samples: number; interval_seconds: number }; reason: string; expected_impact: string; risks: string }
  result: Record<string, unknown>
}
export interface Investigation {
  id: string; mode: AnalysisMode; session_id?: string; status: string; created_at: string
  process_session_id: string | null; system_session_id: string | null; error: string | null
  model: string; anomaly_id: string | null; anomaly_snapshot: Record<string, unknown>
  conclusion: { observations?: AgentClaim[]; hypotheses?: AgentClaim[]; recommendations?: AgentClaim[]; uncertainties?: string[] }
  verification: Record<string, unknown>
  events: { id: number; timestamp: string; state: string; summary: string }[]
  approval: Approval | null
}
export interface AgentToolCall {
  id: string; ordinal: number; name: string; status: string; started_at: string; ended_at: string | null
  arguments: Record<string, unknown>; result: Record<string, unknown>
}

const client = axios.create({ timeout: 15000 })
function record(value: unknown): value is Record<string, unknown> {
  return value !== null && typeof value === 'object'
}
function investigation(data: unknown): Investigation {
  if (!record(data) || typeof data.id !== 'string' || typeof data.status !== 'string'
    || !record(data.conclusion) || !record(data.verification) || !Array.isArray(data.events)) {
    throw new Error('Unexpected investigation response. Check the backend connection.')
  }
  return data as unknown as Investigation
}
export const investigationApi = {
  status: async (): Promise<AgentAvailability> => {
    const { data } = await client.get('/api/investigations/status')
    if (!record(data) || typeof data.configured !== 'boolean' || !record(data.capabilities)) throw new Error('Investigation configuration unavailable.')
    return data as unknown as AgentAvailability
  },
  start: async (mode: AnalysisMode, session_id: string, anomaly_id: string | null) => investigation((await client.post('/api/investigations', { mode, session_id, anomaly_id })).data),
  get: async (id: string) => investigation((await client.get(`/api/investigations/${id}`)).data),
  history: async (mode: AnalysisMode, offset: number): Promise<{ items: Investigation[]; total: number }> => {
    const { data } = await client.get('/api/investigations', { params: { mode, offset, limit: 25 } })
    if (!record(data) || !Array.isArray(data.items) || typeof data.total !== 'number') throw new Error('Investigation history unavailable.')
    return data as unknown as { items: Investigation[]; total: number }
  },
  tools: async (id: string): Promise<{ items: AgentToolCall[]; total: number }> => {
    const { data } = await client.get(`/api/investigations/${id}/tools`, { params: { limit: 100 } })
    if (!record(data) || !Array.isArray(data.items)) throw new Error('Tool history unavailable.')
    return data as unknown as { items: AgentToolCall[]; total: number }
  },
  decide: async (approval: string, decision: 'approve' | 'reject') => investigation((await client.post(`/api/approvals/${approval}/decision`, { decision })).data),
}
