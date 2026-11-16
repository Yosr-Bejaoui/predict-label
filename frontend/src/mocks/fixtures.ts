import type { JobResult } from '../api/types'

type Check = NonNullable<JobResult['report']>['normalized']['checks'][number]
type S = JobResult['status']['status']

const job = (status: S, extra: Partial<JobResult> = {}, error: string | null = null): JobResult => ({
  status: { job_id: 'job1', status, created_at: '2026-01-01T00:00:00Z', error },
  report: null,
  ...extra,
})

const makeChecks = (n: number, statuses: Check['status'][]): Check[] =>
  Array.from({ length: n }, (_, i) => ({
    check_id: `check_${i + 1}`,
    wcag_criterion: `1.${(i % 4) + 1}.${(i % 9) + 1}`,
    level: 'AA',
    scope: 'required',
    status: statuses[i % statuses.length],
    confidence: 0.9,
    evidence: 'Example evidence',
    sources: ['axe-core'],
  }))

const done = (checks: Check[], pdf_url: string | null): JobResult =>
  job('done', {
    report: {
      normalized: {
        schema_version: '1.0.0',
        url: 'https://example.com',
        scanned_at: '2026-01-01T00:00:00Z',
        pages_scanned: 3,
        checks,
      },
      language: 'en',
      report_text: '# Report',
      pdf_url,
    },
  })

const PDF = 'https://example.com/report.pdf'
const ALL: Check['status'][] = ['pass', 'fail', 'needs-review', 'not-applicable', 'not-checked']

export const scenarios = {
  progress: [job('queued'), job('crawling'), job('scanning'), job('generating_report'), done(makeChecks(5, ['pass', 'fail']), PDF)],
  failed: [job('queued'), job('crawling'), job('failed', {}, 'The site could not be reached.')],
  nopdf: [done(makeChecks(5, ['pass', 'fail']), null)],
  mixed: [done(makeChecks(78, ALL), PDF)],
  clean: [done(makeChecks(20, ['pass', 'not-applicable']), null)],
  stuck: [job('scanning')], // utile pour tester le timeout
}