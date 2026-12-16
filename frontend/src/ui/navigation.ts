import { Activity, ChartNoAxesCombined, FileText, Globe, House, ScanLine, Settings2, ShieldCheck, Sparkles } from 'lucide-react'

export const navigation = [
  { mode: 'home', label: 'Home', icon: House },
  { mode: 'process', label: 'Application Monitoring', icon: Activity, group: 'OBSERVE' },
  { mode: 'system', label: 'System & Network Monitoring', icon: Globe },
  { mode: 'analytics', label: 'Analytics', icon: ChartNoAxesCombined, group: 'UNDERSTAND' },
  { mode: 'anomalies', label: 'Anomalies', icon: ScanLine },
  { mode: 'investigation', label: 'AI Investigation', icon: Sparkles },
  { mode: 'reports', label: 'Reports', icon: FileText },
  { mode: 'devsecops', label: 'DevSecOps', icon: ShieldCheck, group: 'SECURITY' },
  { mode: 'settings', label: 'Settings', icon: Settings2, group: 'WORKSPACE' },
] as const
