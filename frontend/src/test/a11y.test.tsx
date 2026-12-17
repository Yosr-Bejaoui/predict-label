import { screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { axe } from 'jest-axe'
import { http, HttpResponse } from 'msw'
import ProgressView from '../components/ProgressView'
import ReportView from '../components/ReportView'
import { SUPPORTED_LANGUAGES } from '../i18n'
import { server } from '../mocks/server'
import SubmitPage from '../pages/SubmitPage'
import type { CheckResult, Report } from '../api/types'
import { renderWithLanguage } from './utils'

const sampleChecks: CheckResult[] = [
  {
    check_id: 'alt_text',
    wcag_criterion: '1.1.1',
    level: 'A',
    scope: 'required',
    status: 'fail',
    confidence: 0.92,
    evidence: 'Missing alt attribute on hero image.',
    sources: ['axe-core'],
  },
  {
    check_id: 'contrast',
    wcag_criterion: '1.4.3',
    level: 'AA',
    scope: 'required',
    status: 'needs-review',
    confidence: 0.65,
    evidence: '',
    sources: ['lighthouse'],
  },
]

const sampleReport = (lang: 'en' | 'fr' | 'ar'): Report => ({
  normalized: {
    url: 'https://example.com',
    scanned_at: '2026-01-01T12:00:00Z',
    pages_scanned: 3,
    checks: sampleChecks,
  },
  language: lang,
  report_text: '# Summary\n\n```html\n<img src="hero.png">\n```',
  pdf_url: 'https://example.com/report.pdf',
})

describe.each(SUPPORTED_LANGUAGES)('jest-axe accessibility in %s', (lang) => {
  it('SubmitPage initial and validation-error states have no violations', async () => {
    const user = userEvent.setup()
    const { container } = await renderWithLanguage(<SubmitPage />, { lang })
    expect((await axe(container)).violations).toEqual([])

    await user.click(screen.getByRole('button', { name: /analyze|analyser|تحليل/i }))
    expect(screen.getByRole('alert')).toBeInTheDocument()
    expect((await axe(container)).violations).toEqual([])
  })

  it('SubmitPage API-error state has no violations', async () => {
    server.use(
      http.post('http://localhost:8000/analyze', () =>
        HttpResponse.json({ detail: 'Server error' }, { status: 500 }),
      ),
    )
    const user = userEvent.setup()
    const { container } = await renderWithLanguage(<SubmitPage />, { lang })
    await user.type(screen.getByRole('textbox'), 'https://example.com')
    await user.click(screen.getByRole('button', { name: /analyze|analyser|تحليل/i }))
    await screen.findByRole('alert')
    expect((await axe(container)).violations).toEqual([])
  })

  it.each(['queued', 'crawling', 'scanning', 'generating_report', 'done', 'failed'] as const)(
    'ProgressView (%s) has no violations',
    async (status) => {
      const { container } = await renderWithLanguage(
        <ProgressView
          status={status}
          error={status === 'failed' ? 'Scan failed' : null}
          timedOut={false}
          onRetry={() => {}}
        />,
        { lang },
      )
      expect((await axe(container)).violations).toEqual([])
    },
  )

  it('ProgressView timedOut state has no violations', async () => {
    const { container } = await renderWithLanguage(
      <ProgressView status='scanning' error={null} timedOut={true} onRetry={() => {}} />,
      { lang },
    )
    expect((await axe(container)).violations).toEqual([])
  })

  it('ReportView default, expanded, and empty-filter states have no violations', async () => {
    const user = userEvent.setup()
    const { container } = await renderWithLanguage(<ReportView report={sampleReport(lang)} />, { lang })
    expect((await axe(container)).violations).toEqual([])

    await user.click(screen.getByRole('button', { name: /1\.1\.1/ }))
    expect((await axe(container)).violations).toEqual([])

    await user.type(screen.getByRole('searchbox'), 'nonexistent-rule-xyz')
    expect((await axe(container)).violations).toEqual([])
  })
})
