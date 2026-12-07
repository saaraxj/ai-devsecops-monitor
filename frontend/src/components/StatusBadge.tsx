export function StatusBadge({ value }: { value: string }) {
  const status = value.toLowerCase()
  const tone = ['running', 'complete', 'completed', 'ready', 'connected', 'low'].includes(status) ? 'positive'
    : ['error', 'failed', 'critical', 'high', 'terminated', 'disconnected', 'rejected'].includes(status) ? 'danger'
    : ['awaiting_approval', 'interrupted', 'reconnecting', 'medium', 'queued', 'connecting'].includes(status) ? 'warning' : 'neutral'
  return <span className={`state-badge state-${tone}`}><span className="badge-dot" />{value}</span>
}
