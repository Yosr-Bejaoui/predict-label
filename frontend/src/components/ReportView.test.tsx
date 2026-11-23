import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import ReportView, { summarizeRequired } from './ReportView'
import type { CheckResult, Report } from '../api/types'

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
  expect(screen.getAllByText(/Low confidence/).length).toBe(78)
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

it('keeps report HTML inert and scrolls code blocks horizontally', () => {
  const { container } = render(<ReportView report={report([check({})], {
    report_text: '<script>window.bad = true</script>\n\n```text\nlong-code-line-that-overflows\n```',
  })} />)
  expect(container.querySelector('script')).not.toBeInTheDocument()
  expect(screen.getByText(/window.bad/)).toBeInTheDocument()
  expect(container.querySelector('pre')).not.toBeNull()
})

it('renders AAA rules in a collapsed best-practice section', () => {
  render(<ReportView report={report([
    check({ check_id: 'sign_language', level: 'AAA', scope: 'optional', wcag_criterion: '1.2.6' }),
  ])} />)
  const details = screen.getByText('Best practice (optional, not counted)').closest('details')
  expect(details).not.toHaveAttribute('open')
  expect(screen.getByText(/1.2.6/)).toBeInTheDocument()
})
