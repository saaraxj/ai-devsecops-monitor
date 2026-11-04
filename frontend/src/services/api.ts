import axios from 'axios'

export interface ProcessInfo {
  pid: number
  name: string
  create_time: number
  username: string | null
}

export interface Session {
  id: string
  pid: number
  process_name: string
  process_create_time: number
  sample_interval_seconds: number
  started_at: string
  stopped_at: string | null
  state: 'running' | 'stopped' | 'terminated' | 'error' | 'interrupted'
  error: string | null
}

export interface Metric {
  id: number
  session_id: string
  timestamp: string
  cpu_percent: number
  rss_bytes: number
  threads: number
  process_status: string
}

export type StreamEvent =
  | { type: 'metric'; data: Metric }
  | { type: 'session_status'; data: Session }
  | { type: 'error'; data: { message: string } }

const client = axios.create({ baseURL: '/api', timeout: 10000 })

export const api = {
  processes: async () => (await client.get<ProcessInfo[]>('/processes')).data,
  sessions: async (offset = 0) => (await client.get<{
    items: Session[]; total: number; offset: number; limit: number
  }>('/sessions', { params: { offset, limit: 10 } })).data,
  start: async (process: ProcessInfo, interval: number) => (await client.post<Session>('/sessions', {
    pid: process.pid, process_create_time: process.create_time, sample_interval_seconds: interval,
  })).data,
  stop: async (id: string) => (await client.post<Session>(`/sessions/${id}/stop`)).data,
}

export function errorMessage(error: unknown): string {
  if (axios.isAxiosError(error)) {
    const detail: unknown = error.response?.data?.detail
    return typeof detail === 'string' ? detail : 'Cannot reach the backend. Check that it is running.'
  }
  return error instanceof Error ? error.message : 'An unexpected error occurred.'
}

export function streamUrl(id: string, afterId: number): string {
  const url = new URL(`/ws/sessions/${encodeURIComponent(id)}`, window.location.href)
  url.protocol = url.protocol === 'https:' ? 'wss:' : 'ws:'
  url.searchParams.set('after_id', String(afterId))
  return url.toString()
}
