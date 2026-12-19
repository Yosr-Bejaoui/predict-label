import { http, HttpResponse } from 'msw'
import i18n, { SUPPORTED_LANGUAGES, type AppLanguage } from '../i18n'
import { server } from '../mocks/server'
import {
  ApiError,
  getApiErrorTranslationKey,
  getReportPdfUrl,
  getResult,
  postAnalyze,
  type ApiErrorKind,
} from './client'

it('builds a PDF download URL for a job id', () => {
  expect(getReportPdfUrl('job id/with spaces')).toMatch(
    /\/result\/job%20id%2Fwith%20spaces\/report\.pdf$/,
  )
})

const failWith = (status: number) =>
  server.use(http.get('*/result/:id', () => HttpResponse.json({ detail: 'x' }, { status })))

it('maps 404', async () => {
  failWith(404)
  await expect(getResult('x')).rejects.toMatchObject({ kind: 'not_found' })
})

it('maps 429', async () => {
  failWith(429)
  await expect(getResult('x')).rejects.toMatchObject({ kind: 'rate_limited' })
})

it('maps network errors', async () => {
  server.use(http.get('*/result/:id', () => HttpResponse.error()))
  await expect(getResult('x')).rejects.toMatchObject({ kind: 'network' })
})

it('maps HTTP 400 analyze responses without exposing server details', async () => {
  server.use(
    http.post('*/analyze', () =>
      HttpResponse.json({ detail: 'internal server detail' }, { status: 400 }),
    ),
  )

  await expect(postAnalyze('https://example.com', 'en')).rejects.toMatchObject({
    kind: 'invalid_url',
    message: 'invalid_url',
  })
})

it.each([408, 504])('maps HTTP %s to timeout', async (status) => {
  failWith(status)
  await expect(getResult('x')).rejects.toMatchObject({ kind: 'timeout' })
})

it('maps other HTTP errors without exposing server details', async () => {
  failWith(500)
  await expect(getResult('x')).rejects.toMatchObject({
    kind: 'other',
    message: 'other',
  })
})

const errorKinds: ApiErrorKind[] = [
  'network',
  'not_found',
  'rate_limited',
  'timeout',
  'invalid_url',
  'other',
]

const errorMessages: Record<AppLanguage, Record<ApiErrorKind, string>> = {
  en: {
    network: 'Cannot reach the server. Check your connection.',
    not_found: 'This job does not exist.',
    rate_limited: 'Too many requests. Please wait a minute and try again.',
    timeout: 'This is taking too long. Please try again.',
    invalid_url: 'This address cannot be scanned. It must be a public website.',
    other: 'Something went wrong. Please try again.',
  },
  fr: {
    network: 'Impossible de joindre le serveur. Vérifiez votre connexion.',
    not_found: "Cette tâche n'existe pas.",
    rate_limited: 'Trop de requêtes. Veuillez patienter une minute, puis réessayer.',
    timeout: 'Cela prend trop de temps. Veuillez réessayer.',
    invalid_url: 'Cette adresse ne peut pas être analysée. Elle doit correspondre à un site web public.',
    other: 'Une erreur s’est produite. Veuillez réessayer.',
  },
  ar: {
    network: 'تعذر الاتصال بالخادم. تحقق من اتصالك.',
    not_found: 'هذه المهمة غير موجودة.',
    rate_limited: 'طلبات كثيرة جدًا. يُرجى الانتظار دقيقة ثم إعادة المحاولة.',
    timeout: 'يستغرق هذا وقتًا طويلاً. يرجى المحاولة مرة أخرى.',
    invalid_url: 'لا يمكن فحص هذا العنوان. يجب أن يكون موقعاً إلكترونياً عاماً.',
    other: 'حدث خطأ ما. يُرجى المحاولة مرة أخرى.',
  },
}

describe.each(SUPPORTED_LANGUAGES)('API error messages in %s', (language) => {
  beforeEach(async () => {
    await i18n.changeLanguage(language)
  })

  afterEach(async () => {
    await i18n.changeLanguage('en')
  })

  it.each(errorKinds)('translates %s errors', (kind) => {
    const error = new ApiError(kind)
    const key = getApiErrorTranslationKey(error)

    expect(i18n.t(key)).toBe(errorMessages[language][kind])
  })
})
