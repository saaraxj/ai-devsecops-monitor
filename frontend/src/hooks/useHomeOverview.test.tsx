import { act, renderHook } from '@testing-library/react'
import { afterEach, beforeEach, expect, it, vi } from 'vitest'
import { homeApi, type HomeSnapshot } from '../services/homeApi'
import { useHomeOverview } from './useHomeOverview'
vi.mock('../services/homeApi', () => ({ homeApi: { snapshot: vi.fn(), activity: vi.fn() } }))
let hidden = false
beforeEach(() => {
  vi.useFakeTimers(); vi.resetAllMocks(); hidden = false
  vi.spyOn(document, 'hidden', 'get').mockImplementation(() => hidden)
  vi.mocked(homeApi.snapshot).mockResolvedValue({ timestamp: new Date().toISOString() } as HomeSnapshot)
  vi.mocked(homeApi.activity).mockResolvedValue({ sessions: [], reports: [], findings: [], notices: [], checkedCaptures: 0, loadedAt: new Date().toISOString() })
})
afterEach(() => { vi.useRealTimers(); vi.restoreAllMocks() })
it('polls sequentially, deduplicates cached samples, pauses while hidden and stops on unmount', async () => {
  const { result, unmount } = renderHook(useHomeOverview)
  await act(async () => { await Promise.resolve() })
  expect(homeApi.snapshot).toHaveBeenCalledTimes(1)
  await act(async () => { await vi.advanceTimersByTimeAsync(5000) })
  expect(homeApi.snapshot).toHaveBeenCalledTimes(2)
  expect(result.current.series).toHaveLength(1)
  act(() => { hidden = true; document.dispatchEvent(new Event('visibilitychange')) })
  await act(async () => { await vi.advanceTimersByTimeAsync(30000) })
  expect(homeApi.snapshot).toHaveBeenCalledTimes(2)
  expect(homeApi.activity).toHaveBeenCalledTimes(1)
  await act(async () => { hidden = false; document.dispatchEvent(new Event('visibilitychange')); await Promise.resolve() })
  expect(homeApi.snapshot).toHaveBeenCalledTimes(3)
  const signal = vi.mocked(homeApi.snapshot).mock.calls.at(-1)![0]!
  unmount()
  expect(signal.aborted).toBe(true)
  await vi.advanceTimersByTimeAsync(30000)
  expect(homeApi.snapshot).toHaveBeenCalledTimes(3)
})
it('does not overlap a slow request and backs off after an error, with a working retry', async () => {
  let reject: (error: Error) => void = () => {}
  vi.mocked(homeApi.snapshot).mockImplementationOnce(() => new Promise((_, failure) => { reject = failure }))
  const { result, unmount } = renderHook(useHomeOverview)
  await act(async () => { await vi.advanceTimersByTimeAsync(20000) })
  expect(homeApi.snapshot).toHaveBeenCalledTimes(1)
  await act(async () => { reject(new Error('Connection unavailable')); await Promise.resolve() })
  expect(result.current.error).toBe('Connection unavailable')
  await act(async () => { await vi.advanceTimersByTimeAsync(5000) })
  expect(homeApi.snapshot).toHaveBeenCalledTimes(1)
  await act(async () => { result.current.refresh(); await Promise.resolve() })
  expect(homeApi.snapshot).toHaveBeenCalledTimes(2)
  expect(result.current.error).toBeNull()
  unmount()
})
