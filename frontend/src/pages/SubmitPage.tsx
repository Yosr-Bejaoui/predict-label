import { useState, type FormEvent } from 'react'
import { useNavigate } from 'react-router-dom'
import { useMutation } from '@tanstack/react-query'
import { useTranslation } from 'react-i18next'
import { postAnalyze, type Language } from '../api/client'

function isHttpUrl(value: string) {
  try {
    const u = new URL(value)
    return u.protocol === 'http:' || u.protocol === 'https:'
  } catch {
    return false
  }
}

export default function SubmitPage() {
  const { t } = useTranslation()
  const navigate = useNavigate()
  const [url, setUrl] = useState('')
  const [language, setLanguage] = useState<Language>('en')
  const [urlError, setUrlError] = useState('')

  const mutation = useMutation({
    mutationFn: () => postAnalyze(url.trim(), language),
    onSuccess: (data) => navigate(`/jobs/${data.job_id}`),
  })

  function onSubmit(e: FormEvent) {
    e.preventDefault()
    if (!isHttpUrl(url.trim())) {
      setUrlError(t('form.urlInvalid'))
      return
    }
    setUrlError('')
    mutation.mutate()
  }

  return (
    <form onSubmit={onSubmit} noValidate className='mx-auto max-w-md space-y-4 p-6'>
      <label htmlFor='url' className='block font-medium'>{t('form.urlLabel')}</label>
      <input
        id='url'
        type='text'
        inputMode='url'
        value={url}
        onChange={(e) => setUrl(e.target.value)}
        aria-invalid={urlError ? true : undefined}
        aria-describedby={urlError ? 'url-error' : undefined}
        className='w-full rounded border p-2'
      />
      {urlError && <p id='url-error' role='alert' className='text-red-700'>{urlError}</p>}

      <label htmlFor='language' className='block font-medium'>{t('form.languageLabel')}</label>
      <select id='language' value={language} onChange={(e) => setLanguage(e.target.value as Language)} className='w-full rounded border p-2'>
        <option value='en'>English</option>
        <option value='fr'>Français</option>
        <option value='ar'>العربية</option>
      </select>

      {mutation.error && <p role='alert' className='text-red-700'>{mutation.error.message}</p>}

      <button type='submit' disabled={mutation.isPending} className='rounded bg-blue-700 px-4 py-2 text-white disabled:opacity-50'>
        {mutation.isPending ? t('form.sending') : t('form.submit')}
      </button>
    </form>
  )
}