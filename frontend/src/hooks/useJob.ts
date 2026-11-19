import { useEffect, useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { getResult } from '../api/client'

type Options = { intervalMs?: number; timeoutMs?: number }

export const DEFAULT_JOB_TIMEOUT_MS = 15 * 60 * 1000

export function useJob(jobId: string, { intervalMs = 2000, timeoutMs = DEFAULT_JOB_TIMEOUT_MS }: Options = {}) {
  const [timedOutFor, setTimedOutFor] = useState<string | null>(null)
  const timedOut = timedOutFor === jobId

  useEffect(() => {
    const timer = setTimeout(() => setTimedOutFor(jobId), timeoutMs)
    return () => clearTimeout(timer)
  }, [jobId, timeoutMs])

  const query = useQuery({
    queryKey: ['job', jobId],
    queryFn: () => getResult(jobId),
    retry: false,
    refetchInterval: (q) => {
      const s = q.state.data?.status.status
      if (s === 'done' || s === 'failed' || timedOut) return false
      return intervalMs
    },
  })

  const s = query.data?.status.status
  const finished = s === 'done' || s === 'failed'
  return { ...query, finished, timedOut: timedOut && !finished }
}