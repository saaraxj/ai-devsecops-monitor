const labels: Record<string, string> = {
  cpu_percent: 'CPU utilization', rss_bytes: 'Resident memory', threads: 'Threads',
  ram_used_bytes: 'Physical RAM used', ram_percent: 'RAM utilization',
  upload_bytes_per_second: 'Upload rate', download_bytes_per_second: 'Download rate',
  disk_read_bytes_per_second: 'Disk read rate', disk_write_bytes_per_second: 'Disk write rate',
  disk_busy_percent: 'Disk busy time',
}
export const metricLabel = (field: string) => labels[field] ?? field.replaceAll('_', ' ')
