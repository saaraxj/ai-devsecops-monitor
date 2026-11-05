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

export type StreamEvent<M = Metric, S = Session> =
  | { type: 'metric'; data: M }
  | { type: 'session_status'; data: S }
  | { type: 'error'; data: { message: string } }

const client = axios.create({ baseURL: '/api', timeout: 10000 })

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null
}

function isProcess(value: unknown): value is ProcessInfo {
  return isRecord(value) && typeof value.pid === 'number' && typeof value.name === 'string'
    && typeof value.create_time === 'number'
    && (value.username === null || typeof value.username === 'string')
}

function isSession(value: unknown): value is Session {
  return isRecord(value) && typeof value.id === 'string' && typeof value.pid === 'number'
    && typeof value.process_name === 'string' && typeof value.process_create_time === 'number'
    && typeof value.sample_interval_seconds === 'number' && typeof value.started_at === 'string'
    && (value.stopped_at === null || typeof value.stopped_at === 'string')
    && typeof value.state === 'string'
    && ['running', 'stopped', 'terminated', 'error', 'interrupted'].includes(value.state)
    && (value.error === null || typeof value.error === 'string')
}

const invalidResponse = () => new Error(
  'The API returned an unexpected response. Open the Vite dashboard on port 5173 and check FastAPI on port 8000.',
)

function sessionResponse(value: unknown): Session {
  if (!isSession(value)) throw invalidResponse()
  return value
}

export const api = {
  processes: async (): Promise<ProcessInfo[]> => {
    const { data } = await client.get<unknown>('/processes')
    if (!Array.isArray(data) || !data.every(isProcess)) throw invalidResponse()
    return data
  },
  sessions: async (offset = 0) => {
    const { data } = await client.get<unknown>('/sessions', { params: { offset, limit: 10 } })
    if (!isRecord(data) || !Array.isArray(data.items) || !data.items.every(isSession)
      || typeof data.total !== 'number' || typeof data.offset !== 'number'
      || typeof data.limit !== 'number') throw invalidResponse()
    return { items: data.items, total: data.total, offset: data.offset, limit: data.limit }
  },
  start: async (process: ProcessInfo, interval: number) => sessionResponse((await client.post<unknown>('/sessions', {
    pid: process.pid, process_create_time: process.create_time, sample_interval_seconds: interval,
  })).data),
  stop: async (id: string) => sessionResponse((await client.post<unknown>(`/sessions/${id}/stop`)).data),
}

export function errorMessage(error: unknown): string {
  if (axios.isAxiosError(error)) {
    const detail: unknown = error.response?.data?.detail
    return typeof detail === 'string' ? detail : 'Cannot reach the backend. Check that it is running.'
  }
  return error instanceof Error ? error.message : 'An unexpected error occurred.'
}

export function streamUrl(id: string, afterId: number, scope = 'process'): string {
  const prefix = scope === 'system' ? '/ws/system/sessions' : '/ws/sessions'
  const url = new URL(`${prefix}/${encodeURIComponent(id)}`, window.location.href)
  url.protocol = url.protocol === 'https:' ? 'wss:' : 'ws:'
  url.searchParams.set('after_id', String(afterId))
  return url.toString()
}
