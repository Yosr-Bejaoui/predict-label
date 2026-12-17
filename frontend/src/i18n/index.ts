import i18n from 'i18next'
import { initReactI18next } from 'react-i18next'
import ar from './ar.json'
import en from './en.json'
import fr from './fr.json'

export const SUPPORTED_LANGUAGES = ['en', 'fr', 'ar'] as const
export type AppLanguage = (typeof SUPPORTED_LANGUAGES)[number]
export const LANG_STORAGE_KEY = 'predict-label-lang'

export function isSupportedLanguage(value: string | null | undefined): value is AppLanguage {
  return !!value && (SUPPORTED_LANGUAGES as readonly string[]).includes(value)
}

function detectInitialLanguage(): AppLanguage {
  const fromUrl = new URLSearchParams(window.location.search).get('lang')?.slice(0, 2).toLowerCase()
  if (isSupportedLanguage(fromUrl)) return fromUrl

  let stored: string | null = null
  try {
    stored = localStorage.getItem(LANG_STORAGE_KEY)
  } catch {
    /* storage unavailable (private mode, etc.) */
  }
  if (isSupportedLanguage(stored)) return stored

  const fromBrowser = navigator.language?.slice(0, 2).toLowerCase()
  if (isSupportedLanguage(fromBrowser)) return fromBrowser
  return 'en'
}

export function applyDocumentLanguage(lng: string) {
  const normalized = lng.slice(0, 2).toLowerCase()
  const lang: AppLanguage = isSupportedLanguage(normalized) ? normalized : 'en'
  document.documentElement.lang = lang
  document.documentElement.dir = lang === 'ar' ? 'rtl' : 'ltr'
  try {
    localStorage.setItem(LANG_STORAGE_KEY, lang)
  } catch {
    /* storage unavailable (private mode, etc.) */
  }
}

const initialLanguage = detectInitialLanguage()

i18n.use(initReactI18next).init({
  lng: initialLanguage,
  fallbackLng: 'en',
  resources: {
    en: { translation: en },
    fr: { translation: fr },
    ar: { translation: ar },
  },
  interpolation: { escapeValue: false },
})

applyDocumentLanguage(initialLanguage)
i18n.on('languageChanged', (lng: string) => applyDocumentLanguage(lng))

export default i18n