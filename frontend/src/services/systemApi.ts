import axios from 'axios'
import type { Session } from './api'

export interface CounterTotals {
  network: Record<string, number | null>
  disk: Record<string, number | null>
}

export interface SystemSession {
  id: string
  mode: 'system'
  sample_interval_seconds: number
  started_at: string
  stopped_at: string | null
  state: Session['state']
  error: string | null
  baseline_counters: Record<string, unknown>
  counter_totals: CounterTotals
  counter_coverage: string[]
}

export interface Storage {
  mountpoint: string
  total_bytes: number | null
  used_bytes: number | null
  free_bytes: number | null
  used_percent: number | null
}

export interface SystemMetric {
  id: number
  session_id: string
  timestamp: string
  elapsed_seconds: number | null
  cpu_percent: number | null
  per_core_percent: (number | null)[]
  ram_total_bytes: number | null
  ram_used_bytes: number | null
  ram_available_bytes: number | null
  ram_percent: number | null
  network_bytes_sent: number | null
  network_bytes_recv: number | null
  network_packets_sent: number | null
  network_packets_recv: number | null
  network_errin: number | null
  network_errout: number | null
  network_dropin: number | null
  network_dropout: number | null
  upload_bytes_per_second: number | null
  download_bytes_per_second: number | null
  disk_read_bytes: number | null
  disk_write_bytes: number | null
  disk_read_count: number | null
  disk_write_count: number | null
  disk_read_bytes_per_second: number | null
  disk_write_bytes_per_second: number | null
  disk_busy_percent: number | null
  network_interfaces: Record<string, Record<string, number | null>>
  disk_devices: Record<string, Record<string, number | null>>
  storage: Storage[]
  session_deltas: CounterTotals
  warnings: string[]
}

export interface SystemInfo {
  scope: 'system-wide'
  interfaces: { name: string; is_up: boolean; speed_mbps: number }[]
  storage: Storage[]
  warnings: string[]
}

const client = axios.create({ baseURL: '/api/system', timeout: 10000 })

function record(value: unknown): value is Record<string, unknown> {
  return value !== null && typeof value === 'object'
}
function session(value: unknown): SystemSession {
  if (!record(value) || value.mode !== 'system' || typeof value.id !== 'string'
    || typeof value.started_at !== 'string' || typeof value.state !== 'string'
    || !record(value.counter_totals) || !record(value.counter_totals.network)
    || !record(value.counter_totals.disk) || !Array.isArray(value.counter_coverage)) {
    throw new Error('Unexpected system API response. Check the backend connection.')
  }
  return value as unknown as SystemSession
}

export const systemApi = {
  info: async (): Promise<SystemInfo> => {
    const { data } = await client.get<unknown>('/info')
    if (!record(data) || !Array.isArray(data.interfaces) || !Array.isArray(data.storage)
      || !Array.isArray(data.warnings)) throw new Error('System information unavailable.')
    return data as unknown as SystemInfo
  },
  start: async (interval: number) => session((await client.post('/sessions', {
    sample_interval_seconds: interval,
  })).data),
  stop: async (id: string) => session((await client.post(`/sessions/${id}/stop`)).data),
  sessions: async (offset = 0): Promise<{ items: SystemSession[]; total: number }> => {
    const { data } = await client.get<unknown>('/sessions', { params: { offset, limit: 10 } })
    if (!record(data) || !Array.isArray(data.items) || typeof data.total !== 'number') {
      throw new Error('System history unavailable.')
    }
    return { items: data.items.map(session), total: data.total }
  },
}
