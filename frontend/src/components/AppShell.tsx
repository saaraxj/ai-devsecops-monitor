import { useContext, useEffect, useRef, type ReactNode } from 'react'
import { ChevronRight, Moon, Sun } from 'lucide-react'
import { navigation } from '../ui/navigation'
import { Sidebar, type MonitoringMode } from './Sidebar'
import { ShellContext } from '../ui/shell-context'
import { usePreferences } from '../ui/preferences'

export function AppShell({ mode, onModeChange, children }: {
  mode: MonitoringMode; onModeChange?: (mode: MonitoringMode) => void; children: ReactNode
}) {
  const { resolvedTheme, setTheme, motion, collapsed, setCollapsed } = usePreferences()
  const content = useRef<HTMLElement>(null)
  const previousMode = useRef(mode)
  useEffect(() => {
    document.documentElement.dataset.theme = resolvedTheme
    document.documentElement.dataset.motion = motion ? 'system' : 'reduced'
    document.querySelector('meta[name="theme-color"]')?.setAttribute('content', resolvedTheme === 'dark' ? '#0b0d17' : '#f4f5fa')
  }, [resolvedTheme, motion])
  useEffect(() => {
    document.title = `AppMonitor AI · ${navigation.find(item => item.mode === mode)?.label}`
    if (previousMode.current !== mode) {
      content.current?.focus({ preventScroll: true })
      window.scrollTo?.({ top: 0, behavior: 'instant' })
      previousMode.current = mode
    }
  }, [mode])
  return <ShellContext value={true}>
    <a className="skip-link" href="#main-content">Skip to content</a>
    <div className={`app-shell${collapsed ? ' sidebar-collapsed' : ''}`}>
      <Sidebar mode={mode} onModeChange={onModeChange} collapsed={collapsed} onToggle={() => setCollapsed(!collapsed)} />
      <div className="workspace">
        <div className="workspace-bar">
          <div className="breadcrumbs"><span>Workspace</span><ChevronRight size={14} /><strong>{navigation.find(item => item.mode === mode)?.label}</strong></div>
          <button className="icon-button theme-toggle" aria-label={`Switch to ${resolvedTheme === 'dark' ? 'light' : 'dark'} theme`}
            title={`Switch to ${resolvedTheme === 'dark' ? 'light' : 'dark'} theme`}
            onClick={() => setTheme(resolvedTheme === 'dark' ? 'light' : 'dark')}>
            {resolvedTheme === 'dark' ? <Sun size={18} /> : <Moon size={18} />}
          </button>
        </div>
        <main ref={content} id="main-content" tabIndex={-1}>{children}</main>
      </div>
    </div>
  </ShellContext>
}

/** Standalone pages retain their navigation; App supplies one persistent shell. */
export function PageLayout({ mode, onModeChange, children }: {
  mode: MonitoringMode; onModeChange?: (mode: MonitoringMode) => void; children: ReactNode
}) {
  const embedded = useContext(ShellContext)
  const page = <div className={`page page-${mode}`}>{children}</div>
  return embedded ? page : <AppShell mode={mode} onModeChange={onModeChange}>{page}</AppShell>
}
