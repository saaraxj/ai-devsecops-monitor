import { act, render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, expect, it, vi } from 'vitest'
import { ReportProgress } from './ReportProgress'
import { reportApi, type ReportInfo } from '../services/reportApi'

vi.mock('../services/reportApi', async original => ({
  ...await original<typeof import('../services/reportApi')>(),
  reportApi: { history: vi.fn(), pdf: (id: string) => '/api/reports/' + id + '/pdf' },
}))
beforeEach(() => vi.resetAllMocks())

it('links a completed automatic report to the original capture', async () => {
  vi.mocked(reportApi.history).mockResolvedValue({ items: [{
    id: 'ready', status: 'completed', artifacts: [{ kind: 'pdf' }],
  } as ReportInfo], total: 1 })
  const open = vi.fn()
  render(<ReportProgress mode="system" sessionId="capture" onOpen={open} />)
  expect(await screen.findByText('Report: completed')).toBeInTheDocument()
  expect(reportApi.history).toHaveBeenCalledWith('system', 'capture')
  expect(screen.getByRole('link')).toHaveAttribute('href', '/api/reports/ready/pdf')
  await userEvent.click(screen.getByRole('button'))
  expect(open).toHaveBeenCalledOnce()
})

it('keeps the capture and Reports access visible when status fails', async () => {
  vi.mocked(reportApi.history).mockRejectedValue(new Error('Connection refused'))
  render(<ReportProgress mode="process" sessionId="capture" />)
  expect(await screen.findByText('Report: status unavailable')).toBeInTheDocument()
  expect(screen.getByRole('button')).toBeEnabled()
  expect(screen.queryByRole('link')).not.toBeInTheDocument()
})

it('reports no queued job honestly when automatic generation is disabled', async () => {
  vi.mocked(reportApi.history).mockResolvedValue({ items: [], total: 0 })
  render(<ReportProgress mode="system" sessionId="capture" />)
  expect(await screen.findByText('Report: not queued')).toBeInTheDocument()
  expect(screen.getByText('No automatic report is queued.', { exact: false })).toBeInTheDocument()
})


it('resumes automatic report status after a temporary backend disconnection', async () => {
  vi.useFakeTimers()
  try {
    vi.mocked(reportApi.history).mockRejectedValueOnce(new Error('offline')).mockResolvedValue({
      items: [{ id: 'restored', status: 'completed', artifacts: [] } as unknown as ReportInfo], total: 1,
    })
    render(<ReportProgress mode="system" sessionId="capture" />)
    await act(async () => {})
    expect(screen.getByText('Report: status unavailable')).toBeInTheDocument()
    await act(async () => { await vi.advanceTimersByTimeAsync(3000) })
    expect(screen.getByText('Report: completed')).toBeInTheDocument()
  } finally { vi.useRealTimers() }
})
