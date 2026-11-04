import { useEffect, useState } from 'react'
import { streamUrl, type Metric, type Session, type StreamEvent } from '../services/api'

export function useSessionStream(id: string | undefined, onSession: (session: Session) => void) {
  const [metrics, setMetrics] = useState<Metric[]>([])
  const [connection, setConnection] = useState('idle')
  const [streamError, setStreamError] = useState<string | null>(null)

  useEffect(() => {
    setMetrics([])
    setStreamError(null)
    if (!id) { setConnection('idle'); return }
    let disposed = false
    let terminal = false
    let cursor = 0
    let retry: ReturnType<typeof setTimeout> | undefined
    let socket: WebSocket
    function connect() {
      if (disposed || !id) return
      setConnection('connecting')
      socket = new WebSocket(streamUrl(id, cursor))
      socket.onopen = () => { if (!disposed) { setConnection('connected'); setStreamError(null) } }
      socket.onmessage = (message) => {
        if (disposed) return
        try {
          const event: StreamEvent = JSON.parse(message.data)
          if (event.type === 'metric' && event.data.id > cursor) {
            cursor = event.data.id
            setMetrics(previous => [...previous, event.data].slice(-300))
          } else if (event.type === 'session_status') {
            terminal = event.data.state !== 'running'
            onSession(event.data)
          } else if (event.type === 'error') {
            terminal = true
            setStreamError(event.data.message)
          }
        } catch { setStreamError('Received an invalid monitoring message.') }
      }
      socket.onclose = () => {
        if (disposed) return
        setConnection(terminal ? 'complete' : 'reconnecting')
        if (!terminal) retry = setTimeout(connect, 1500)
      }
      socket.onerror = () => { if (!disposed) setStreamError('Live connection unavailable; retrying…') }
    }
    connect()
    return () => { disposed = true; clearTimeout(retry); socket?.close() }
  }, [id, onSession])

  return { metrics, connection, streamError }
}
