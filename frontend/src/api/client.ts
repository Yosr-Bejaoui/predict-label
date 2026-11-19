import type { AnalyzeRequest, JobResult } from './types'

const BASE = import.meta.env.VITE_API_URL ?? '/api'

export type Language = NonNullable<AnalyzeRequest['language']>
export type ApiErrorKind = 'network' | 'not_found' | 'rate_limited' | 'other'

export class ApiError extends Error {
  kind: ApiErrorKind
  constructor(kind: ApiErrorKind, message: string) {
    super(message)
    this.kind = kind
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let res: Response
  try {
    res = await fetch(BASE + path, init)
  } catch {
    throw new ApiError('network', 'Cannot reach the server. Check your connection.')
  }
  if (res.ok) return (await res.json()) as T
  if (res.status === 404) throw new ApiError('not_found', 'This job does not exist.')
  if (res.status === 429) throw new ApiError('rate_limited', 'Too many requests. Please wait a minute and try again.')
  const body = await res.json().catch(() => null)
  const detail = typeof body?.detail === 'string' ? body.detail : 'Something went wrong.'
  throw new ApiError('other', detail)
}

export const postAnalyze = (url: string, language: Language) =>
  request<{ job_id: string }>('/analyze', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ url, language }),
  })

export const getResult = (jobId: string) => request<JobResult>(`/result/${jobId}`)