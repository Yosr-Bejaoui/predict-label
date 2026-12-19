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
    if (urlError || mutation.isError) {
      errorSummaryRef.current?.focus()
    }
  }, [urlError, mutation.isError])

  function onSubmit(e: FormEvent) {
    e.preventDefault()
    if (!isHttpUrl(url.trim())) {
      setUrlError(t('form.urlInvalid'))
      return
    }
    setUrlError('')
    mutation.mutate()
  }

  const hasErrors = Boolean(urlError || mutation.error)

  return (
    <div className="landing-grid">
      <section className="landing-copy" aria-labelledby="submit-heading">
        <p className="eyebrow"><span className="eyebrow-dot" aria-hidden="true" />{t('form.eyebrow')}</p>
        <h1 ref={headingRef} id="submit-heading" tabIndex={-1} className="landing-title">
          {t('pages.submit.heading')}
          <span>{t('form.headingAccent')}</span>
        </h1>
        <p className="landing-description">{t('form.intro')}</p>

        <div className="value-list" aria-label={t('form.benefitsLabel')}>
          <div className="value-item">
            <span className="value-icon" aria-hidden="true">
              <svg viewBox="0 0 24 24" fill="none"><path d="M12 3 20 6v5.8c0 4.8-3.3 8.3-8 9.8-4.7-1.5-8-5-8-9.8V6l8-3Z" stroke="currentColor" strokeWidth="1.7" /><path d="m8.5 12 2.2 2.2 4.8-4.8" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" /></svg>
            </span>
            <span>{t('form.benefitOne')}</span>
          </div>
          <div className="value-item">
            <span className="value-icon" aria-hidden="true">
              <svg viewBox="0 0 24 24" fill="none"><rect x="4" y="4" width="16" height="16" rx="3" stroke="currentColor" strokeWidth="1.7" /><path d="M8 9h8M8 12h5M8 15h7" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" /></svg>
            </span>
            <span>{t('form.benefitTwo')}</span>
          </div>
          <div className="value-item">
            <span className="value-icon" aria-hidden="true">
              <svg viewBox="0 0 24 24" fill="none"><path d="M4 19V5m0 14h16" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" /><path d="m7 15 3.4-4 3 2 5.6-6" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" /><path d="M16 7h3v3" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" /></svg>
            </span>
            <span>{t('form.benefitThree')}</span>
          </div>
        </div>

        <div className="landing-note">
          <span className="note-icon" aria-hidden="true">i</span>
          <p>{t('form.disclaimer')}</p>
        </div>
      </section>

      <section className="analyze-card" aria-labelledby="analyze-card-heading">
        <div className="card-heading">
          <div className="card-heading-icon" aria-hidden="true">
            <svg viewBox="0 0 24 24" fill="none"><circle cx="11" cy="11" r="6.8" stroke="currentColor" strokeWidth="1.7" /><path d="m16 16 4.2 4.2M8 11h6M11 8v6" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" /></svg>
          </div>
          <div>
            <h2 id="analyze-card-heading">{t('form.cardTitle')}</h2>
            <p>{t('form.cardDescription')}</p>
          </div>
        </div>

        <form onSubmit={onSubmit} noValidate className="analyze-form">
          {hasErrors && (
            <div
              ref={errorSummaryRef}
              tabIndex={-1}
              role="alert"
              className="error-summary"
            >
              <h3 className="font-semibold">{t('form.errorSummaryHeading')}</h3>
              <ul className="mt-1 list-disc ps-5">
                {urlError && (
                  <li>
                    <a href="#url" className="underline">{urlError}</a>
                  </li>
                )}
                {mutation.error && <li>{t(getApiErrorTranslationKey(mutation.error))}</li>}
              </ul>
            </div>
          )}

          <div>
            <label htmlFor="url" className="field-label">{t('form.urlLabel')}</label>
            <div className="url-field">
              <span className="url-field-icon" aria-hidden="true">
                <svg viewBox="0 0 24 24" fill="none"><circle cx="12" cy="12" r="8.5" stroke="currentColor" strokeWidth="1.6" /><path d="M3.8 12h16.4M12 3.5c2.1 2.3 3.1 5.1 3.1 8.5s-1 6.2-3.1 8.5c-2.1-2.3-3.1-5.1-3.1-8.5s1-6.2 3.1-8.5Z" stroke="currentColor" strokeWidth="1.4" /></svg>
              </span>
              <input
                id="url"
                type="text"
                inputMode="url"
                autoComplete="url"
                dir="auto"
                placeholder="https://example.com"
                value={url}
                onChange={(e) => setUrl(e.target.value)}
                aria-invalid={urlError ? true : undefined}
                aria-describedby={urlError ? 'url-error' : 'url-hint'}
                className="url-input"
              />
            </div>
            {urlError ? (
              <p id="url-error" className="field-error">{urlError}</p>
            ) : (
              <p id="url-hint" className="field-hint">{t('form.urlHint')}</p>
            )}
          </div>

          <div>
            <label htmlFor="language" className="field-label">{t('form.languageLabel')}</label>
            <div className="select-field">
              <select id="language" value={language} onChange={(e) => setLanguage(e.target.value as Language)} className="language-select">
                <option value="en">English</option>
                <option value="fr">Français</option>
                <option value="ar">العربية</option>
              </select>
              <svg aria-hidden="true" viewBox="0 0 20 20" fill="none"><path d="m5 7.5 5 5 5-5" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" /></svg>
            </div>
            <p className="field-hint">{t('form.languageHint')}</p>
          </div>

          <button type="submit" disabled={mutation.isPending} className="analyze-button">
            <span>{mutation.isPending ? t('form.sending') : t('form.submit')}</span>
            {!mutation.isPending && <svg aria-hidden="true" viewBox="0 0 20 20" fill="none" className="rtl:rotate-180"><path d="M3.5 10h13m-5-5 5 5-5 5" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" /></svg>}
            {mutation.isPending && <span className="button-spinner" aria-hidden="true" />}
          </button>
        </form>
        <div className="card-footnote">
          <span className="privacy-dot" aria-hidden="true" />
          <span>{t('form.privacyNote')}</span>
        </div>
      </section>
    </div>
  )
}