import { useEffect, useRef, useState, type FormEvent } from 'react'
import { useNavigate } from 'react-router-dom'
import { useMutation } from '@tanstack/react-query'
import { useTranslation } from 'react-i18next'
import { getApiErrorTranslationKey, postAnalyze, type Language } from '../api/client'
import { isSupportedLanguage } from '../i18n'

function isHttpUrl(value: string) {
  try {
    const u = new URL(value)
    return u.protocol === 'http:' || u.protocol === 'https:'
  } catch {
    return false
  }
}

export default function SubmitPage() {
  const { t, i18n } = useTranslation()
  const navigate = useNavigate()
  const headingRef = useRef<HTMLHeadingElement>(null)
  const errorSummaryRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    document.title = t('pages.submit.title')
  }, [t])

  useEffect(() => {
    headingRef.current?.focus()
  }, [])
  const [url, setUrl] = useState('')
  const [language, setLanguage] = useState<Language>(() =>
    isSupportedLanguage(i18n.language) ? i18n.language : 'en',
  )
  const [urlError, setUrlError] = useState('')

  const mutation = useMutation({
    mutationFn: () => postAnalyze(url.trim(), language),
    onSuccess: (data) => navigate(`/jobs/${data.job_id}`),
  })

  useEffect(() => {
    if (mutation.isError) {
      errorSummaryRef.current?.focus()
    }
  }, [mutation.isError])

  function onSubmit(e: FormEvent) {
    e.preventDefault()
    if (!isHttpUrl(url.trim())) {
      setUrlError(t('form.urlInvalid'))
      requestAnimationFrame(() => errorSummaryRef.current?.focus())
      return
    }
    setUrlError('')
    mutation.mutate()
  }

  const hasErrors = Boolean(urlError || mutation.error)

  return (
    <form onSubmit={onSubmit} noValidate className='mx-auto max-w-md space-y-4 p-6'>
      <h1 ref={headingRef} tabIndex={-1} className='text-2xl font-bold'>
        {t('pages.submit.heading')}
      </h1>

      {hasErrors && (
        <div
          ref={errorSummaryRef}
          tabIndex={-1}
          role='alert'
          className='rounded border border-red-700 bg-red-50 p-3 text-red-800'
        >
          <h2 className='font-semibold'>{t('form.errorSummaryHeading')}</h2>
          <ul className='mt-1 list-disc ps-5'>
            {urlError && (
              <li>
                <a href='#url' className='underline'>
                  {urlError}
                </a>
              </li>
            )}
            {mutation.error && <li>{t(getApiErrorTranslationKey(mutation.error))}</li>}
          </ul>
        </div>
      )}

      <label htmlFor='url' className='block font-medium'>{t('form.urlLabel')}</label>
      <input
        id='url'
        type='text'
        inputMode='url'
        dir='auto'
        value={url}
        onChange={(e) => setUrl(e.target.value)}
        aria-invalid={urlError ? true : undefined}
        aria-describedby={urlError ? 'url-error' : undefined}
        className='min-h-[44px] w-full rounded border p-2'
      />
      {urlError && <p id='url-error' className='text-red-700'>{urlError}</p>}

      <label htmlFor='language' className='block font-medium'>{t('form.languageLabel')}</label>
      <select id='language' value={language} onChange={(e) => setLanguage(e.target.value as Language)} className='min-h-[44px] w-full rounded border p-2'>
        <option value='en'>English</option>
        <option value='fr'>Français</option>
        <option value='ar'>العربية</option>
      </select>

      <button type='submit' disabled={mutation.isPending} className='min-h-[44px] rounded bg-blue-700 px-4 py-2 text-white disabled:opacity-50'>
        {mutation.isPending ? t('form.sending') : t('form.submit')}
      </button>
    </form>
  )
}