import { beforeEach, expect, it, vi } from 'vitest'
import { api } from './api'
import { systemApi } from './systemApi'
import { analyticsApi } from './analyticsApi'
import { reportApi } from './reportApi'
import { homeApi } from './homeApi'
vi.mock('./api', async original => ({ ...await original<typeof import('./api')>(), api: { sessions: vi.fn(), start: vi.fn() } }))
vi.mock('./systemApi', () => ({ systemApi: { sessions: vi.fn(), start: vi.fn() } }))
vi.mock('./analyticsApi', () => ({ analyticsApi: { anomalies: vi.fn(), analyze: vi.fn(), train: vi.fn() } }))
vi.mock('./reportApi', () => ({ reportApi: { history: vi.fn(), generate: vi.fn() } }))
beforeEach(() => {
  vi.resetAllMocks()
  vi.mocked(api.sessions).mockResolvedValue({ items: [], total: 0, offset: 0, limit: 10 })
  vi.mocked(systemApi.sessions).mockResolvedValue({ items: [], total: 0 })
  vi.mocked(reportApi.history).mockResolvedValue({ items: [], total: 0 })
  vi.mocked(analyticsApi.anomalies).mockResolvedValue({ items: [], total: 0 })
})
it('loads both existing history namespaces without initiating capture, analysis, ML or reports', async () => {
  const result = await homeApi.activity()
  expect(api.sessions).toHaveBeenCalledTimes(1)
  expect(systemApi.sessions).toHaveBeenCalledTimes(1)
  expect(reportApi.history).toHaveBeenCalledWith('process')
  expect(reportApi.history).toHaveBeenCalledWith('system')
  expect(result.sessions).toEqual([])
  expect(result.findings).toEqual([])
  expect(result.notices).toEqual([])
  for (const action of [api.start, systemApi.start, analyticsApi.analyze, analyticsApi.train, reportApi.generate]) expect(action).not.toHaveBeenCalled()
})
it('keeps independent history available and discloses a failed source', async () => {
  vi.mocked(api.sessions).mockRejectedValue(new Error('Application history offline'))
  const item = { id: 'saved', mode: 'system' as const, session_id: 'capture', version: 3, status: 'completed', created_at: '2026-12-08T00:00:00Z', completed_at: null, error: null, investigation_id: null, artifacts: [] }
  vi.mocked(reportApi.history).mockResolvedValue({ items: [item], total: 1 })
  const result = await homeApi.activity()
  expect(result.reports).toContainEqual(item)
  expect(result.notices[0]).toContain('Application history offline')
})
