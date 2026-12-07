import { useEffect, useId, useRef, useState } from 'react'
import { Info } from 'lucide-react'

export function HelpTip({ label, children }: { label: string; children: string }) {
  const id = useId()
  const dismissed = useRef(false)
  const button = useRef<HTMLButtonElement>(null)
  const tooltip = useRef<HTMLSpanElement>(null)
  const closeTimer = useRef<ReturnType<typeof setTimeout>>(undefined)
  const [open, setOpen] = useState(false)
  const [position, setPosition] = useState({ left: 8, top: 8 })
  function show() {
    clearTimeout(closeTimer.current)
    if (dismissed.current) return
    const bounds = button.current?.getBoundingClientRect()
    if (bounds) {
      const height = tooltip.current?.offsetHeight ?? 100
      const width = Math.min(235, window.innerWidth - 24)
      setPosition({
        left: Math.max(12, Math.min(bounds.left, window.innerWidth - width - 12)),
        top: bounds.bottom + height + 8 < window.innerHeight ? bounds.bottom + 8 : Math.max(8, bounds.top - height - 8),
      })
    }
    setOpen(true)
  }
  useEffect(() => () => clearTimeout(closeTimer.current), [])
  useEffect(() => {
    if (!open) return
    const close = () => setOpen(false)
    window.addEventListener('scroll', close, true)
    window.addEventListener('resize', close)
    return () => { window.removeEventListener('scroll', close, true); window.removeEventListener('resize', close) }
  }, [open])
  return <span className="help-tip" onMouseEnter={show} onMouseLeave={() => { dismissed.current = false; closeTimer.current = setTimeout(() => setOpen(false), 100) }}
    onBlur={event => { if (!event.currentTarget.contains(event.relatedTarget)) setOpen(false) }}
    onKeyDown={event => { if (event.key === 'Escape') { clearTimeout(closeTimer.current); dismissed.current = true; setOpen(false) } }}>
    <button ref={button} className="help-button" type="button" aria-label={`About ${label}`} aria-describedby={id}
      aria-expanded={open} onFocus={() => { dismissed.current = false; show() }} onClick={() => { dismissed.current = false; show() }}><Info size={14} /></button>
    <span ref={tooltip} id={id} role="tooltip" style={position} className={`tooltip${open ? ' tooltip-open' : ''}`}>{children}</span>
  </span>
}
