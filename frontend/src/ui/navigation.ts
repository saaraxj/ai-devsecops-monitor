import { Activity, ChartNoAxesCombined, FileText, Globe, ScanLine, Settings2, Sparkles } from 'lucide-react'

export const navigation = [
  { mode: 'process', label: 'Application Monitoring', icon: Activity, group: 'OBSERVE' },
  { mode: 'system', label: 'System & Network Monitoring', icon: Globe },
  { mode: 'analytics', label: 'Analytics', icon: ChartNoAxesCombined, group: 'UNDERSTAND' },
  { mode: 'anomalies', label: 'Anomalies', icon: ScanLine },
  { mode: 'investigation', label: 'AI Investigation', icon: Sparkles },
  { mode: 'reports', label: 'Reports', icon: FileText },
  { mode: 'settings', label: 'Settings', icon: Settings2, group: 'WORKSPACE' },
] as const
