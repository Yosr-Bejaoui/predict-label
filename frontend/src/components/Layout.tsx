import { useTranslation } from 'react-i18next'
import { Outlet } from 'react-router-dom'
import LanguageSelector from './LanguageSelector'

export default function Layout() {
  const { t } = useTranslation()

  return (
    <div className="app-shell min-h-screen">
      <a
        href="#main-content"
        className="sr-only focus:not-sr-only focus:fixed focus:start-4 focus:top-4 focus:z-50 focus:rounded-xl focus:bg-slate-950 focus:px-4 focus:py-3 focus:text-white"
      >
        {t('nav.skipToMain')}
      </a>
      <header className="mx-auto flex max-w-7xl items-center justify-between px-4 py-4 sm:px-6 lg:px-8">
        <div className="brand-lockup">
          <span className="brand-mark" aria-hidden="true">
            <svg viewBox="0 0 40 40" fill="none">
              <path d="M20 3.5 34 9v10.2c0 8.4-5.8 14.6-14 17.3-8.2-2.7-14-8.9-14-17.3V9l14-5.5Z" fill="currentColor" />
              <path d="m13.3 20.2 4.3 4.3 9.2-9.2" stroke="white" strokeWidth="2.8" strokeLinecap="round" strokeLinejoin="round" />
            </svg>
          </span>
          <span className="text-[15px] font-bold tracking-[-0.04em] text-slate-950 sm:text-base">Predict<span className="text-teal-700">-</span>Label</span>
        </div>
        <div className="language-control">
          <LanguageSelector />
        </div>
      </header>
      <main id="main-content" tabIndex={-1} className="mx-auto min-h-[calc(100vh-136px)] max-w-7xl px-4 pb-8 sm:px-6 lg:px-8">
        <Outlet />
      </main>
      <footer className="site-footer mx-auto flex max-w-7xl items-center justify-between gap-4 border-t border-slate-200/80 px-4 py-5 text-xs text-slate-500 sm:px-6 lg:px-8">
        <span className="footer-brand">
          <span className="footer-mark" aria-hidden="true">
            <svg viewBox="0 0 20 20" fill="none">
              <path d="M10 1.7 16.7 4v5c0 4-2.8 7-6.7 8.3C6.1 16 3.3 13 3.3 9V4L10 1.7Z" stroke="currentColor" strokeWidth="1.4" />
              <path d="m7.2 9.5 1.8 1.8 3.8-3.8" stroke="currentColor" strokeWidth="1.4" strokeLinecap="round" strokeLinejoin="round" />
            </svg>
          </span>
          <span>{t('nav.footerNote')}</span>
        </span>
        <span className="footer-status">
          <span className="footer-status-dot" aria-hidden="true" />
          {t('nav.footerStatus')}
        </span>
      </footer>
    </div>
  )
}
