import { useEffect, useState } from 'react'
import { errorMessage } from '../services/api'
import { homeApi, type HomeActivity, type HomeSnapshot } from '../services/homeApi'

export function useHomeOverview() {
  const [snapshot, setSnapshot] = useState<HomeSnapshot>()
  const [series, setSeries] = useState<HomeSnapshot[]>([])
  const [activity, setActivity] = useState<HomeActivity>()
  const [error, setError] = useState<string | null>(null)
  const [activityError, setActivityError] = useState<string | null>(null)
  const [loading, setLoading] = useState(true)
  const [refreshing, setRefreshing] = useState(false)
  const [refresh, setRefresh] = useState(0)
  const [now, setNow] = useState(Date.now())
  useEffect(() => {
    const timer = window.setInterval(() => { if (!document.hidden) setNow(Date.now()) }, 1000)
    return () => clearInterval(timer)
  }, [])
  useEffect(() => {
    let disposed = false
    let timer: ReturnType<typeof setTimeout>
    let controller: AbortController | undefined
    let busy = false
    async function poll() {
      if (disposed || document.hidden || busy) return
      busy = true; setRefreshing(true)
      controller = new AbortController()
      let delay = 5000
      try {
        const next = await homeApi.snapshot(controller.signal)
        if (disposed) return
        setSnapshot(next); setError(null); setNow(Date.now())
        setSeries(previous => previous.at(-1)?.timestamp === next.timestamp ? previous : [...previous, next].slice(-60))
      } catch (cause) { if (!disposed && !controller.signal.aborted) { setError(errorMessage(cause)); delay = 10000 } }
      finally {
        busy = false
        if (!disposed) { setLoading(false); setRefreshing(false); timer = setTimeout(() => void poll(), delay) }
      }
    }
    function visibility() { clearTimeout(timer); if (!document.hidden) void poll() }
    void poll()
    document.addEventListener('visibilitychange', visibility)
    return () => { disposed = true; clearTimeout(timer); controller?.abort(); document.removeEventListener('visibilitychange', visibility) }
  }, [refresh])
  useEffect(() => {
    let disposed = false
    let timer: ReturnType<typeof setTimeout>
    let busy = false
    async function poll() {
      if (disposed || document.hidden || busy) return
      busy = true
      try { const next = await homeApi.activity(); if (!disposed) { setActivity(next); setActivityError(null) } }
      catch (cause) { if (!disposed) setActivityError(errorMessage(cause)) }
      finally { busy = false; if (!disposed) timer = setTimeout(() => void poll(), 30000) }
    }
    function visibility() { clearTimeout(timer); if (!document.hidden) void poll() }
    void poll()
    document.addEventListener('visibilitychange', visibility)
    return () => { disposed = true; clearTimeout(timer); document.removeEventListener('visibilitychange', visibility) }
  }, [refresh])
  return { snapshot, series, activity, error, activityError, loading, refreshing, now, refresh: () => setRefresh(value => value + 1) }
}
