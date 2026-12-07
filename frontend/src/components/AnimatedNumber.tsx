import { useEffect, useRef } from 'react'
import { usePreferences } from '../ui/preferences'

const format = (value: number) => value.toLocaleString(undefined, { maximumFractionDigits: 1 })
export function AnimatedNumber({ value }: { value: number | null | undefined }) {
  const element = useRef<HTMLSpanElement>(null)
  const previous = useRef(value)
  const { motion } = usePreferences()
  useEffect(() => {
    const startValue = previous.current
    previous.current = value
    if (value == null || !element.current) return
    const target = element.current
    if (startValue == null || !motion || window.matchMedia?.('(prefers-reduced-motion: reduce)').matches) {
      target.textContent = format(value)
      return
    }
    let frame: number
    const start = performance.now()
    function tick(now: number) {
      const progress = Math.min(1, (now - start) / 220)
      target.textContent = format(startValue! + (value! - startValue!) * (1 - (1 - progress) ** 3))
      if (progress < 1) frame = requestAnimationFrame(tick)
    }
    frame = requestAnimationFrame(tick)
    return () => cancelAnimationFrame(frame)
  }, [value, motion])
  return <span ref={element}>{value == null ? '—' : format(value)}</span>
}
