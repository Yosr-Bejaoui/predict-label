import type { ChangeEvent } from 'react'
import { useTranslation } from 'react-i18next'
import { useSearchParams } from 'react-router-dom'
import { isSupportedLanguage, type AppLanguage } from '../i18n'

const LANGUAGE_NAMES: Record<AppLanguage, string> = {
  en: 'English',
  fr: 'Français',
  ar: 'العربية',
}

export default function LanguageSelector() {
  const { t, i18n } = useTranslation()
  const [, setSearchParams] = useSearchParams()

  const current: AppLanguage = isSupportedLanguage(i18n.resolvedLanguage)
    ? i18n.resolvedLanguage
    : 'en'

  function handleChange(e: ChangeEvent<HTMLSelectElement>) {
    const next = e.target.value
    if (!isSupportedLanguage(next)) return

    void i18n.changeLanguage(next)
    setSearchParams(
      (prev) => {
        const params = new URLSearchParams(prev)
        params.set('lang', next)
        return params
      },
      { replace: true },
    )
  }

  return (
    <div className="flex items-center gap-2">
      <label htmlFor="ui-lang" className="text-sm font-medium">
        {t('nav.languageSelectorLabel')}
      </label>
      <select
        id="ui-lang"
        value={current}
        onChange={handleChange}
        className="min-h-[44px] rounded border px-2 py-1"
      >
        {(Object.keys(LANGUAGE_NAMES) as AppLanguage[]).map((code) => (
          <option key={code} value={code} lang={code}>
            {LANGUAGE_NAMES[code]}
          </option>
        ))}
      </select>
    </div>
  )
}