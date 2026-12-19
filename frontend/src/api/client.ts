import type { AnalyzeRequest, JobResult } from './types'

const BASE = import.meta.env.VITE_API_URL ?? '/api'

export type Language = NonNullable<AnalyzeRequest['language']>
export type ApiErrorKind = 'network' | 'not_found' | 'rate_limited' | 'timeout' | 'invalid_url' | 'other'

export class ApiError extends Error {
  kind: ApiErrorKind
  constructor(kind: ApiErrorKind) {
    super(kind)
    this.kind = kind
  }
}

const API_ERROR_TRANSLATION_KEYS: Record<ApiErrorKind, string> = {
  network: 'apiErrors.network',
  not_found: 'apiErrors.notFound',
  rate_limited: 'apiErrors.rateLimited',
  timeout: 'apiErrors.timeout',
  invalid_url: 'apiErrors.invalidUrl',
  other: 'apiErrors.other',
}

export function getApiErrorTranslationKey(error: unknown): string {
  return error instanceof ApiError ? API_ERROR_TRANSLATION_KEYS[error.kind] : API_ERROR_TRANSLATION_KEYS.other
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let res: Response
  try {
    res = await fetch(BASE + path, init)
  } catch {
    throw new ApiError('network')
  }
  if (res.ok) return (await res.json()) as T
  if (res.status === 400) throw new ApiError('invalid_url')
  if (res.status === 404) throw new ApiError('not_found')
  if (res.status === 408 || res.status === 504) throw new ApiError('timeout')
  if (res.status === 429) throw new ApiError('rate_limited')
  throw new ApiError('other')
}

export const postAnalyze = (url: string, language: Language) =>
  request<{ job_id: string }>('/analyze', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ url, language }),
  })

export const getResult = (jobId: string) => request<JobResult>(`/result/${jobId}`)

export const getReportPdfUrl = (jobId: string) =>
  `${BASE}/result/${encodeURIComponent(jobId)}/report.pdf`