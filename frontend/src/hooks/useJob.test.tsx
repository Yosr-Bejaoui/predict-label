import type { ReactNode } from 'react'
import { renderHook, waitFor } from '@testing-library/react'
import { QueryClientProvider } from '@tanstack/react-query'
import { DEFAULT_JOB_TIMEOUT_MS, useJob } from './useJob'
import { getCalls, setScenario } from '../mocks/handlers'
import { makeClient } from '../test/utils'

const wrapper = ({ children }: { children: ReactNode }) => (
  <QueryClientProvider client={makeClient()}>{children}</QueryClientProvider>
)
const wait = (ms: number) => new Promise((r) => setTimeout(r, ms))

it('uses a 15-minute default timeout', () => {
  expect(DEFAULT_JOB_TIMEOUT_MS).toBe(15 * 60 * 1000)
})

it('stops polling at done', async () => {
  setScenario('progress') // 5 réponses, la 5e est done
  const { result } = renderHook(() => useJob('job1', { intervalMs: 10, timeoutMs: 5000 }), { wrapper })
  await waitFor(() => expect(result.current.data?.status.status).toBe('done'))
  await wait(100)
  expect(getCalls()).toBe(5)
})

it('stops polling at failed', async () => {
  setScenario('failed') // 3 réponses, la 3e est failed
  const { result } = renderHook(() => useJob('job1', { intervalMs: 10, timeoutMs: 5000 }), { wrapper })
  await waitFor(() => expect(result.current.data?.status.status).toBe('failed'))
  await wait(100)
  expect(getCalls()).toBe(3)
})

it('times out when the job never finishes', async () => {
  setScenario('stuck')
  const { result } = renderHook(() => useJob('job1', { intervalMs: 10, timeoutMs: 100 }), { wrapper })
  await waitFor(() => expect(result.current.timedOut).toBe(true))
  const before = getCalls()
  await wait(100)
  expect(getCalls()).toBe(before)
})