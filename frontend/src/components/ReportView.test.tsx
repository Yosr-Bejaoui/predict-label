import { axe } from 'jest-axe'
import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import i18n, { SUPPORTED_LANGUAGES } from '../i18n'
import ReportView, { summarizeRequired } from './ReportView'
import type { CheckResult, Report } from '../api/types'
import { renderWithLanguage } from '../test/utils'

const check = (overrides: Partial<CheckResult>): CheckResult => ({
  check_id: 'alt_text',
  wcag_criterion: '1.1.1',
  level: 'A',
  scope: 'required',
  status: 'pass',
  confidence: 0.9,
  evidence: 'Evidence',
  sources: ['axe-core'],
  ...overrides,
})

const report = (checks: CheckResult[], extra: Partial<Report> = {}): Report => ({
  normalized: {
    url: 'https://example.com',
    scanned_at: '2026-01-01T12:00:00Z',
    pages_scanned: 3,
    checks,
  },
  language: 'en',
  report_text: '# Summary\n\nNo issues.',
  pdf_url: 'https://example.com/report.pdf',
  ...extra,
})

it('counts only required checks like the Python summary', () => {
  expect(summarizeRequired([
    check({ status: 'pass' }),
    check({ status: 'fail', check_id: 'captions', evidence: 'Missing captions', scope: 'required' }),
    check({ status: 'pass', check_id: 'sign_language', scope: 'optional' }),
  ])).toEqual({
    pass: 1,
    fail: 1,
    'needs-review': 0,
    'not-applicable': 0,
    'not-checked': 0,
  })
})

it('renders zero failures and 78 not-checked checks without inventing problems', () => {
  const checks = Array.from({ length: 78 }, (_, index) =>
    check({ check_id: `check_${index + 1}`, wcag_criterion: '1.1.1', status: 'not-checked', confidence: 0 }))
  render(<ReportView report={report(checks)} />)
  expect(screen.getAllByText('Not checked').length).toBeGreaterThan(0)
  expect(screen.getAllByText('0', { selector: 'dd' })).toHaveLength(4)
  expect(screen.getByText('78', { selector: 'dd' })).toBeInTheDocument()
  expect(screen.getAllByRole('cell', { name: /Low confidence/ })).toHaveLength(78)
})

it('sorts failures first and supports row expansion', async () => {
  const user = userEvent.setup()
  render(<ReportView report={report([
    check({ check_id: 'pass_rule', status: 'pass', wcag_criterion: '1.2.1' }),
    check({ check_id: 'fail_rule', status: 'fail', wcag_criterion: '1.1.1', evidence: 'This is the evidence' }),
  ])} />)
  const rows = screen.getAllByRole('row')
  expect(rows[1]).toHaveTextContent('1.1.1')
  await user.click(screen.getByRole('button', { name: /1.1.1/ }))
  expect(screen.getByRole('button', { name: /1.1.1/ })).toHaveAttribute('aria-expanded', 'true')
  expect(screen.getByText(/This is the evidence/)).toBeInTheDocument()
})

it('disables PDF export and explains why when pdf_url is null', () => {
  render(<ReportView report={report([check({})], { pdf_url: null })} />)
  expect(screen.getByRole('button', { name: 'Download PDF' })).toBeDisabled()
  expect(screen.getByText(/unavailable/)).toBeInTheDocument()
})

it('uses the job PDF endpoint when the report has no pre-generated PDF URL', () => {
  render(
    <ReportView
      report={report([check({})], { pdf_url: null })}
      pdfDownloadUrl="/api/result/job1/report.pdf"
    />,
  )

  expect(screen.getByRole('link', { name: 'Download PDF' })).toHaveAttribute(
    'href',
    '/api/result/job1/report.pdf',
  )
  expect(screen.queryByText(/unavailable/)).not.toBeInTheDocument()
})

it('keeps report HTML inert and scrolls code blocks horizontally', () => {
  const { container } = render(<ReportView report={report([check({})], {
    report_text: '<script>window.bad = true</script>\n\n```text\nlong-code-line-that-overflows\n```',
  })} />)
  expect(container.querySelector('script')).not.toBeInTheDocument()
  expect(screen.getByText(/window.bad/)).toBeInTheDocument()
  expect(container.querySelector('pre')).not.toBeNull()
})

it('renders structured report headings and GFM tables accessibly', async () => {
  const { container } = render(<ReportView report={report([check({})], {
    report_text: [
      '# Accessibility audit',
      '',
      'A concise introduction for the site owner.',
      '',
      '## 1. Overview',
      '',
      'This scan covered the public pages.',
      '',
      '## 2. Required results',
      '',
      '| Status | Count |',
      '| :--- | ---: |',
      '| Pass | 4 |',
    ].join('\n'),
  })} />)

  expect(screen.getByRole('heading', { name: 'Accessibility audit' })).toBeInTheDocument()
  expect(screen.getByText('A concise introduction for the site owner.')).toBeInTheDocument()
  expect(screen.getByRole('heading', { name: '1. Overview' })).toBeInTheDocument()
  expect(screen.queryByRole('navigation', { name: 'Contents' })).not.toBeInTheDocument()
  expect(container.querySelector('.report-markdown table')).not.toBeNull()
  expect(screen.getByRole('cell', { name: '4' })).toBeInTheDocument()
  expect((await axe(container)).violations).toEqual([])
})

it('blocks untrusted Markdown images and unsafe link protocols', () => {
  const rawHtml = '<img src=x onerror=alert(1)>'
  const { container } = render(<ReportView report={report([check({})], {
    report_text: [
      '![x](https://attacker.example/p.png?d=secret)',
      rawHtml,
      '[click](javascript:alert(1))',
      '[mail](mailto:a@b.c)',
      '[ok](https://example.com)',
    ].join('\n\n'),
  })} />)

  expect(container.querySelector('img')).not.toBeInTheDocument()
  expect(container.textContent).toContain('x')
  expect(container.textContent).toContain(rawHtml)

  const links = Array.from(container.querySelectorAll('.markdown-body a'))
  const clickLink = links.find((link) => link.textContent === 'click')
  const mailLink = links.find((link) => link.textContent === 'mail')
  const okLink = links.find((link) => link.textContent === 'ok')
  expect(clickLink?.getAttribute('href')).toBeNull()
  expect(mailLink?.getAttribute('href')).toBeNull()
  expect(okLink).toHaveAttribute('href', 'https://example.com')
  expect(okLink).toHaveAttribute('target', '_blank')
  expect(okLink).toHaveAttribute('rel', 'noopener noreferrer')
})

it('renders page URLs as text and evidence Markdown safely', async () => {
  const rawHtml = '<img src=x onerror=alert(1)>'
  const user = userEvent.setup()
  const maliciousReport = report([check({
    status: 'fail',
    evidence: `# 1.4.3Contrast (Minimum)\n\n**Preuve**axe-core: ${rawHtml}`,
  })])
  maliciousReport.normalized.url = rawHtml

  const { container } = render(<ReportView report={maliciousReport} />)
  await user.click(screen.getByRole('button', { name: /1.1.1/ }))

  expect(container.querySelector('img')).not.toBeInTheDocument()
  expect(container.textContent).toContain(rawHtml)
  expect(screen.getByRole('heading', { name: '1.4.3Contrast (Minimum)' })).toBeInTheDocument()
  expect(screen.getByText('Preuve')).toHaveProperty('tagName', 'STRONG')
})

it('has no accessibility violations for fail rows, collapsed or expanded', async () => {
  const user = userEvent.setup()
  const { container } = render(<ReportView report={report([
    check({ status: 'fail', evidence: 'Missing alternative text' }),
  ])} />)

  expect((await axe(container)).violations).toEqual([])
  await user.click(screen.getByRole('button', { name: /1.1.1/ }))
  expect((await axe(container)).violations).toEqual([])
})

it('has no accessibility violations for not-checked rows', async () => {
  const { container } = render(<ReportView report={report([
    check({ status: 'not-checked', confidence: 0 }),
  ])} />)

  expect((await axe(container)).violations).toEqual([])
})

it('has no accessibility violations when PDF is unavailable', async () => {
  const { container } = render(<ReportView report={report(
    [check({})],
    { pdf_url: null },
  )} />)

  expect((await axe(container)).violations).toEqual([])
})

it('has no accessibility violations for an Arabic right-to-left report', async () => {
  const { container } = render(<ReportView report={report(
    [check({})],
    { language: 'ar', report_text: '# تقرير\n\nنتائج الفحص.' },
  )} />)

  expect(container.querySelector('article')).toHaveAttribute('dir', 'rtl')
  expect((await axe(container)).violations).toEqual([])
})

it('renders AAA rules in a collapsed best-practice section', () => {
  render(<ReportView report={report([
    check({ check_id: 'sign_language', level: 'AAA', scope: 'optional', wcag_criterion: '1.2.6' }),
  ])} />)
  const details = screen.getByText('Best practice (optional, not counted)').closest('details')
  expect(details).not.toHaveAttribute('open')
  expect(screen.getByText(/1.2.6/)).toBeInTheDocument()
})

it('uses the French pass label without claiming compliance', async () => {
  const label = 'Aucun problème détecté'
  const { container } = await renderWithLanguage(
    <ReportView report={report(
      [check({ status: 'pass' })],
      { language: 'fr' },
    )} />,
    { lang: 'fr' },
  )

  expect(screen.getByText(label, { selector: 'dt' })).toBeInTheDocument()
  expect(screen.getByRole('cell', { name: new RegExp(label) })).toBeInTheDocument()
  expect(screen.getByRole('option', { name: label })).toBeInTheDocument()
  expect(label.toLowerCase()).not.toContain('onforme')
  expect((await axe(container)).violations).toEqual([])
})

describe.each(SUPPORTED_LANGUAGES)('report limitation note in %s', (lang) => {
  it('is visible and has no accessibility violations', async () => {
    const { container } = await renderWithLanguage(
      <ReportView report={report([check({})], { language: lang })} />,
      { lang },
    )

    expect(screen.getByText(i18n.t('report.limitNote'))).toBeVisible()
    expect((await axe(container)).violations).toEqual([])
  })
})
