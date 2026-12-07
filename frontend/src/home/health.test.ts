import { describe, expect, it } from 'vitest'
import { currentInsights, greeting, performanceHealth } from './health'
import type { HomeSnapshot } from '../services/homeApi'
const now = Date.parse('2026-12-08T12:00:00Z')
const snapshot = (cpu = 0, ram = 0, storage: number | null = 0): HomeSnapshot => ({
  scope: 'system-wide', timestamp: new Date(now).toISOString(), storage_timestamp: new Date(now).toISOString(), interval_seconds: 5,
  cpu_percent: cpu, ram_percent: ram, ram_used_bytes: 0, ram_total_bytes: 1000,
  upload_bytes_per_second: null, download_bytes_per_second: null, storage: [{ mountpoint: '/', total_bytes: 100, used_bytes: storage, free_bytes: 100 - (storage ?? 0), used_percent: storage }],
  warnings: [], active_process_sessions: [], active_system_sessions: [],
})
describe('transparent resource headroom score', () => {
  it.each([[0, 0, 0, 100], [60, 70, 80, 100], [80, 85, 90, 50], [100, 100, 100, 0], [100, 0, 0, 60]])(
    'scores observed CPU %s RAM %s storage %s as %s', (cpu, ram, storage, expected) => {
      expect(performanceHealth(snapshot(cpu, ram, storage), now).score).toBe(expected)
    })
  it('never improves when CPU pressure rises and discloses each weighted factor', () => {
    let previous = 100
    for (let cpu = 0; cpu <= 100; cpu++) {
      const health = performanceHealth(snapshot(cpu), now)
      expect(health.score!).toBeLessThanOrEqual(previous)
      previous = health.score!
      expect(health.factors.map(item => item.weight)).toEqual([40, 40, 20])
    }
  })
  it.each([null, -1, 101, NaN, Infinity])('withholds the score for missing/invalid CPU %s', cpu => {
    expect(performanceHealth({ ...snapshot(), cpu_percent: cpu }, now).score).toBeNull()
  })
  it('requires all volume measurements and uses the worst volume rather than a sum', () => {
    const data = snapshot(0, 0, 90)
    data.storage.push({ ...data.storage[0], mountpoint: '/other', used_percent: 0 })
    expect(performanceHealth(data, now).score).toBe(90)
    data.storage[1].used_percent = null
    expect(performanceHealth(data, now).score).toBeNull()
    expect(performanceHealth({ ...data, storage: [] }, now).score).toBeNull()
  })
  it('withholds stale, disconnected, future-clock and incomplete snapshots', () => {
    expect(performanceHealth(undefined, now).score).toBeNull()
    expect(performanceHealth(snapshot(), now, true).score).toBeNull()
    expect(performanceHealth(snapshot(), now + 16000).score).toBeNull()
    expect(performanceHealth(snapshot(), now - 6000).score).toBeNull()
    expect(performanceHealth({ ...snapshot(), storage_timestamp: new Date(now - 46000).toISOString() }, now).score).toBeNull()
    expect(performanceHealth({ ...snapshot(), ram_percent: null }, now).score).toBeNull()
  })
  it('classifies scores without claiming a diagnosis and does not penalize unknown network capacity', () => {
    expect(performanceHealth(snapshot(), now).classification).toBe('Comfortable headroom')
    expect(performanceHealth(snapshot(80, 85, 90), now).classification).toBe('Under load')
    expect(performanceHealth(snapshot(100, 100, 100), now).classification).toBe('High resource pressure')
    expect(performanceHealth({ ...snapshot(), download_bytes_per_second: 10 ** 9 }, now).score).toBe(100)
  })
})
it('produces insights only from fresh measured values and makes cautious recommendations', () => {
  const insights = currentInsights(snapshot(90, 90, 95), now)
  expect(insights.map(item => item.text).join(' ')).toContain('90.0%')
  expect(insights.map(item => item.text).join(' ')).toContain('not evidence of a memory leak')
  expect(insights.map(item => item.text).join(' ')).toContain('95.0%')
  expect(currentInsights(snapshot(), now + 16000)).toEqual([])
  expect(currentInsights(snapshot(), now, true)).toEqual([])
  expect(currentInsights({ ...snapshot(), cpu_percent: null }, now)).toEqual([])
})
it('personalizes greetings at local morning, afternoon and evening boundaries', () => {
  expect(greeting(8, 'Ari')).toBe('Good morning, Ari.')
  expect(greeting(12, '')).toBe('Good afternoon, there.')
  expect(greeting(18, 'Ari')).toBe('Good evening, Ari.')
})
