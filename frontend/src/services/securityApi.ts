import axios from 'axios'

export type SecurityLevel = 'info' | 'low' | 'medium' | 'high' | 'critical' | 'unknown'
export type ScannerName = 'pip-audit' | 'npm-audit' | 'bandit' | 'semgrep'
export interface SecurityAvailability {
  projects: string[]; scanners: Record<ScannerName, boolean>; threshold: 'low' | 'medium' | 'high' | 'critical'
  ai_configured: boolean; configuration_error: string | null
  limits: { source_files: number; snapshot_bytes: number; scanner_seconds: number; audit_scanner_seconds: number }; scope: string
}
export interface SecurityFinding {
  id: string; scanner: ScannerName; vulnerability_id: string; description: string; severity: SecurityLevel
  package: string | null; installed_version: string | null; patched_versions: string[]; aliases: string[]
  file: string | null; line: number | null; cvss_score: number | null; cvss_vector: string | null; cvss_source: string | null
  url: string | null; manual_recommendation: string
}
export interface SecurityAudit {
  id: string; project: string; status: string; threshold: string; started_at: string; completed_at: string | null
  previous_id: string | null; use_ai: boolean; finding_count: number; error: string | null
  gate: { status: string; threshold?: string; blocking_count?: number; unknown_severity_count?: number; incomplete_scanners?: string[]; reason?: string | null }
  scanners: { scanner: ScannerName; status: string; errors: string[] }[]
  coverage: { source_files?: number; manifests?: string[]; partial?: boolean; excluded?: string[]; scope_exclusions?: string[]; bytes?: number }
  findings: SecurityFinding[]
  ai: { status: string; selection?: string; error?: string; summary?: string; findings_reviewed?: number; total_findings?: number; withheld?: number
    recommendations?: { finding_ids: string[]; priority: string; explanation: string; recommendation: string; verification: string }[] }
  comparison: { baseline_id?: string; not_observed?: string[]; remaining?: string[]; new?: string[]; unverified?: string[]; limitation?: string }
}
const client = axios.create({ baseURL: '/api/security', timeout: 15000 })
export const securityApi = {
  status: async () => (await client.get<SecurityAvailability>('/status')).data,
  history: async (offset = 0) => (await client.get<{ items: SecurityAudit[]; total: number }>('/audits', { params: { offset, limit: 25 } })).data,
  get: async (id: string) => (await client.get<SecurityAudit>(`/audits/${encodeURIComponent(id)}`)).data,
  start: async (project: string, threshold: SecurityAvailability['threshold'], use_ai: boolean, rescan_of?: string) =>
    (await client.post<SecurityAudit>('/audits', { project, threshold, use_ai, authorized: true, rescan_of })).data,
}
