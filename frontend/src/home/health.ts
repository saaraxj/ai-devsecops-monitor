import type { HomeSnapshot } from '../services/homeApi'

export const greeting = (hour: number, name: string) => `Good ${hour < 12 ? 'morning' : hour < 18 ? 'afternoon' : 'evening'}, ${name || 'there'}.`
export const validPercent = (value: unknown): value is number => typeof value === 'number' && Number.isFinite(value) && value >= 0 && value <= 100
export const ageSeconds = (timestamp: string | undefined, now: number) => timestamp ? (now - Date.parse(timestamp)) / 1000 : Infinity
export const isFresh = (timestamp: string | undefined, now: number, maxAge = 15) => {
  const age = ageSeconds(timestamp, now)
  return Number.isFinite(age) && age >= -5 && age <= maxAge
}
export interface HealthFactor { label: string; value: number | null; weight: number; threshold: number; pointsLost: number | null }
export function performanceHealth(snapshot: HomeSnapshot | undefined, now: number, disconnected = false) {
  const storage = snapshot?.storage ?? []
  const completeStorage = storage.length > 0 && storage.every(item => validPercent(item.used_percent))
  const worstStorage = completeStorage ? Math.max(...storage.map(item => item.used_percent!)) : null
  const inputs = [
    { label: 'CPU load', value: snapshot?.cpu_percent, weight: 40, threshold: 60 },
    { label: 'RAM usage', value: snapshot?.ram_percent, weight: 40, threshold: 70 },
    { label: 'Most-used volume', value: worstStorage, weight: 20, threshold: 80 },
  ]
  const factors: HealthFactor[] = inputs.map(item => ({ ...item,
    value: validPercent(item.value) ? item.value : null,
    pointsLost: validPercent(item.value) ? item.weight * Math.max(0, (item.value - item.threshold) / (100 - item.threshold)) : null,
  }))
  const missing = factors.filter(item => item.value === null).map(item => item.label)
  const fresh = !disconnected && isFresh(snapshot?.timestamp, now) && isFresh(snapshot?.storage_timestamp, now, 45)
  const score = fresh && !missing.length ? Math.max(0, Math.min(100, Math.round(100 - factors.reduce((sum, item) => sum + item.pointsLost!, 0)))) : null
  const classification = score === null ? 'Insufficient current data' : score >= 80 ? 'Comfortable headroom' : score >= 50 ? 'Under load' : 'High resource pressure'
  return { score, classification, factors, missing, fresh }
}

export function currentInsights(snapshot: HomeSnapshot | undefined, now: number, disconnected = false) {
  if (!snapshot || disconnected || !isFresh(snapshot.timestamp, now)) return []
  const insights: { title: string; text: string; tone: string }[] = []
  if (validPercent(snapshot.cpu_percent)) insights.push(snapshot.cpu_percent >= 85
    ? { title: 'CPU is busy in this sample', text: `CPU load is ${snapshot.cpu_percent.toFixed(1)}%. If responsiveness stays slow, inspect running applications before deciding what to close. A single sample does not establish a fault.`, tone: 'warning' }
    : { title: 'CPU utilization observed', text: `CPU load is ${snapshot.cpu_percent.toFixed(1)}% in the latest snapshot. This describes current utilization, not a hardware diagnosis.`, tone: 'positive' })
  if (validPercent(snapshot.ram_percent) && snapshot.ram_percent >= 85) insights.push({ title: 'Memory is heavily used', text: `${snapshot.ram_percent.toFixed(1)}% of physical RAM is in use. Closing applications you no longer need may free memory; this is not evidence of a memory leak.`, tone: 'warning' })
  if (isFresh(snapshot.storage_timestamp, now, 45)) snapshot.storage.filter(item => validPercent(item.used_percent) && item.used_percent >= 90).slice(0, 2).forEach(item => insights.push({ title: `Limited free space on ${item.mountpoint}`, text: `${item.used_percent!.toFixed(1)}% is used. Review storage and files you control before moving or deleting anything.`, tone: 'warning' }))
  if (snapshot.upload_bytes_per_second != null && snapshot.download_bytes_per_second != null) insights.push({ title: 'Network activity is measured', text: `${(snapshot.download_bytes_per_second / 1024).toFixed(1)} KiB/s down · ${(snapshot.upload_bytes_per_second / 1024).toFixed(1)} KiB/s up across visible interfaces. Traffic volume alone does not indicate poor performance.`, tone: 'neutral' })
  return insights
}
