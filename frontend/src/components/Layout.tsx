import { useTranslation } from 'react-i18next'
import { Outlet } from 'react-router-dom'
import LanguageSelector from './LanguageSelector'

export default function Layout() {
  const { t } = useTranslation()

  return (
    <>
      <a
        href="#main-content"
        className="sr-only focus:not-sr-only focus:fixed focus:start-4 focus:top-4 focus:z-50 focus:rounded focus:bg-blue-700 focus:px-4 focus:py-2 focus:text-white"
      >
        {t('nav.skipToMain')}
      </a>
      <header className="mx-auto flex max-w-6xl justify-end p-4">
        <LanguageSelector />
      </header>
      <main id="main-content" tabIndex={-1}>
        <Outlet />
      </main>
      <footer className="mx-auto max-w-6xl p-4 text-sm text-gray-700">
        {t('nav.footerNote')}
      </footer>
    </>
  )
}
