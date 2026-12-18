import { useMemo, useState } from 'react'
import { useTranslation } from 'react-i18next'
import ReactMarkdown, { type Components } from 'react-markdown'
import rules from '../data/rules.json'
import type { CheckResult, Report } from '../api/types'

type Rule = {
  check_id: string
  wcag_id: string
  name: string
  level: 'A' | 'AA' | 'AAA'
  principle: string
}

const statusOrder: Record<CheckResult['status'], number> = {
  fail: 0,
  'needs-review': 1,
  pass: 2,
  'not-applicable': 3,
  'not-checked': 4,
}

const levelOrder: Record<CheckResult['level'], number> = { A: 0, AA: 1, AAA: 2 }

const statusIcon: Record<CheckResult['status'], string> = {
  fail: '\u2716',
  'needs-review': '?',
  pass: '\u2714',
  'not-applicable': '\u2014',
  'not-checked': '\u25cb',
}

const confidenceKey = (confidence: number) =>
  confidence >= 0.8 ? 'high' : confidence >= 0.5 ? 'medium' : 'low'

const markdownComponents: Components = {
  a: ({ children, href }) => (
    <a href={href || undefined} target="_blank" rel="noopener noreferrer">{children}</a>
  ),
  img: ({ alt }) => alt ?? null,
  pre: ({ children }) => (
    <pre dir="ltr" className="text-start">{children}</pre>
  ),
  code: ({ children }) => (
    <code dir="ltr">{children}</code>
  ),
}

function transformMarkdownUrl(url: string) {
  try {
    const protocol = new URL(url).protocol
    return protocol === 'http:' || protocol === 'https:' ? url : ''
  } catch {
    return ''
  }
}

export function summarizeRequired(checks: CheckResult[]) {
  const counts: Record<CheckResult['status'], number> = {
    pass: 0,
    fail: 0,
    'needs-review': 0,
    'not-applicable': 0,
    'not-checked': 0,
  }
  for (const check of checks) {
    if (check.scope === 'required') counts[check.status] += 1
  }
  return counts
}

function compareWcag(a: string, b: string) {
  const pa = a.split('.').map(Number)
  const pb = b.split('.').map(Number)
  for (let i = 0; i < Math.max(pa.length, pb.length); i += 1) {
    const delta = (pa[i] ?? 0) - (pb[i] ?? 0)
    if (delta !== 0) return delta
  }
  return 0
}

export default function ReportView({ report }: { report: Report }) {
  const { t } = useTranslation()
  const [statusFilter, setStatusFilter] = useState('all')
  const [levelFilter, setLevelFilter] = useState('all')
  const [search, setSearch] = useState('')
  const [requiredOnly, setRequiredOnly] = useState(true)
  const [expanded, setExpanded] = useState<Set<string>>(new Set())
  const ruleById = useMemo(() => new Map((rules as Rule[]).map((rule) => [rule.check_id, rule])), [])
  const normalized = report.normalized
  const counts = summarizeRequired(normalized.checks)
  const date = new Intl.DateTimeFormat(report.language === 'ar' ? 'ar' : report.language, {
    dateStyle: 'long',
    timeStyle: 'short',
  }).format(new Date(normalized.scanned_at))
  const dir = report.language === 'ar' ? 'rtl' : 'ltr'

  const visibleChecks = normalized.checks
    .filter((check) => {
      if (requiredOnly && check.scope !== 'required') return false
      if (statusFilter !== 'all' && check.status !== statusFilter) return false
      if (levelFilter !== 'all' && check.level !== levelFilter) return false
      const rule = ruleById.get(check.check_id)
      const haystack = `${check.check_id} ${check.wcag_criterion} ${rule?.name ?? ''}`.toLowerCase()
      return haystack.includes(search.trim().toLowerCase())
    })
    .sort((a, b) =>
      statusOrder[a.status] - statusOrder[b.status] ||
      levelOrder[a.level] - levelOrder[b.level] ||
      a.confidence - b.confidence ||
      compareWcag(a.wcag_criterion, b.wcag_criterion),
    )

  const optionalChecks = normalized.checks.filter((check) => check.scope === 'optional' && check.level === 'AAA')
  const toggleExpanded = (checkId: string) => {
    setExpanded((current) => {
      const next = new Set(current)
      if (next.has(checkId)) next.delete(checkId)
      else next.add(checkId)
      return next
    })
  }

  return (
    <article lang={report.language} dir={dir} className="mx-auto max-w-6xl p-4 sm:p-6">
      <header className="mb-6">
        <h1 className="text-2xl font-bold">{t('report.heading')}</h1>
        <p className="mt-2">{t('report.limitNote')}</p>
        <dl className="mt-3 grid gap-2 sm:grid-cols-2">
          <div><dt className="font-semibold">{t('report.meta.url')}</dt><dd className="break-all"><bdi dir="ltr">{normalized.url}</bdi></dd></div>
          <div><dt className="font-semibold">{t('report.meta.scanDate')}</dt><dd>{date}</dd></div>
          <div><dt className="font-semibold">{t('report.meta.pagesScanned')}</dt><dd>{normalized.pages_scanned}</dd></div>
          <div><dt className="font-semibold">{t('report.meta.reportLanguage')}</dt><dd>{report.language}</dd></div>
        </dl>
        {report.pdf_url ? (
          <a className="mt-4 inline-flex min-h-[44px] items-center rounded bg-blue-700 px-4 py-2 text-white" href={report.pdf_url}>{t('report.pdf.download')}</a>
        ) : (
          <button type="button" disabled aria-describedby="pdf-disabled" className="mt-4 min-h-[44px] rounded px-4 py-2">{t('report.pdf.download')}</button>
        )}
        {report.pdf_url === null && <p id="pdf-disabled" className="mt-1 text-sm">{t('report.pdf.unavailable')}</p>}
      </header>

      <section aria-labelledby="summary-heading" className="mb-6">
        <h2 id="summary-heading" className="text-xl font-semibold">{t('report.summary.heading')}</h2>
        <dl className="mt-3 grid grid-cols-2 gap-3 sm:grid-cols-5">
          {(Object.keys(counts) as CheckResult['status'][]).map((status) => (
            <div key={status} className="rounded border p-3">
              <dt>{t(`report.status.${status}`)}</dt><dd className="text-2xl font-bold">{counts[status]}</dd>
            </div>
          ))}
        </dl>
      </section>

      <section aria-labelledby="rules-heading">
        <h2 id="rules-heading" className="text-xl font-semibold">{t('report.rules.heading')}</h2>
        <div className="my-3 flex flex-wrap gap-3">
          <label>{t('report.filters.status')} <select className="min-h-[44px] rounded border px-2" value={statusFilter} onChange={(event) => setStatusFilter(event.target.value)}>
            <option value="all">{t('report.filters.all')}</option>
            {(['fail', 'needs-review', 'pass', 'not-applicable', 'not-checked'] as CheckResult['status'][]).map((status) =>
              <option key={status} value={status}>{t(`report.status.${status}`)}</option>)}
          </select></label>
          <label>{t('report.filters.level')} <select className="min-h-[44px] rounded border px-2" value={levelFilter} onChange={(event) => setLevelFilter(event.target.value)}>
            <option value="all">{t('report.filters.all')}</option><option value="A">A</option><option value="AA">AA</option><option value="AAA">AAA</option>
          </select></label>
          <label>{t('report.filters.search')} <input type="search" dir="auto" className="min-h-[44px] rounded border px-2" value={search} onChange={(event) => setSearch(event.target.value)} /></label>
          <label className="inline-flex min-h-[44px] items-center gap-2"><input type="checkbox" className="h-5 w-5" checked={requiredOnly} onChange={(event) => setRequiredOnly(event.target.checked)} /> {t('report.filters.requiredOnly')}</label>
        </div>

        <p aria-live="polite" className="mb-2 text-sm text-gray-700">
          {t('report.rules.showingCount', { visible: visibleChecks.length, total: normalized.checks.length })}
        </p>

        <div className="overflow-x-auto">
          <table className="w-full border-collapse">
            <caption className="sr-only">{t('report.table.caption')}</caption>
            <thead><tr><th scope="col">{t('report.table.rule')}</th><th scope="col">{t('report.table.level')}</th><th scope="col">{t('report.table.status')}</th><th scope="col">{t('report.table.confidence')}</th></tr></thead>
            <tbody>
              {visibleChecks.map((check) => {
                const rule = ruleById.get(check.check_id)
                const isExpanded = expanded.has(check.check_id)
                const confLabel = t(`report.confidence.${confidenceKey(check.confidence)}`)
                return [
                  <tr key={check.check_id}>
                    <th scope="row" className="border p-2 text-start font-normal">
                      <button
                        type="button"
                        aria-expanded={isExpanded}
                        aria-controls={`details-${check.check_id}`}
                        onClick={() => toggleExpanded(check.check_id)}
                        className="min-h-[44px] w-full text-start font-semibold"
                      >
                        {isExpanded ? (
                          <span aria-hidden="true">{'\u25bc'}</span>
                        ) : (
                          <span aria-hidden="true" className="inline-block rtl:rotate-180">{'\u25b6'}</span>
                        )}{' '}
                        <bdi dir="ltr">{check.wcag_criterion}</bdi>{' '}
                        <bdi dir="auto">{rule?.name ?? check.check_id}</bdi>
                      </button>
                    </th>
                    <td className="border p-2">{check.level}</td>
                    <td className={`border p-2 status-${check.status}`}><span aria-hidden="true">{statusIcon[check.status]}</span> {t(`report.status.${check.status}`)}</td>
                    <td className="border p-2">{confLabel} <bdi dir="ltr">({check.confidence.toFixed(2)})</bdi></td>
                  </tr>,
                  <tr
                    key={`${check.check_id}-details`}
                    id={`details-${check.check_id}`}
                    hidden={!isExpanded}
                  >
                    <td colSpan={4} className="border p-3">
                      <p className="break-words whitespace-pre-wrap"><strong>{t('report.details.evidence')}:</strong> {check.evidence ? <span dir="auto">{check.evidence}</span> : t('report.details.noEvidence')}</p>
                      <p><strong>{t('report.details.sources')}:</strong> {check.sources?.length ? <bdi dir="ltr">{check.sources.join(', ')}</bdi> : t('report.details.noSources')}</p>
                      <p><strong>{t('report.details.confidence')}:</strong> {confLabel}</p>
                    </td>
                  </tr>,
                ]
              })}
            </tbody>
          </table>
        </div>
        {visibleChecks.length === 0 && <p className="mt-3">{t('report.empty')}</p>}
      </section>

      {optionalChecks.length > 0 && (
        <details className="mt-6">
          <summary>{t('report.optional.summary')}</summary>
          <p className="mt-2">{t('report.optional.aaaRules')}: <bdi dir="ltr">{optionalChecks.map((check) => check.wcag_criterion).join(', ')}</bdi></p>
        </details>
      )}

      {report.report_text && (
        <section aria-labelledby="generated-heading" className="mt-8">
          <h2 id="generated-heading" className="text-xl font-semibold">{t('report.generatedHeading')}</h2>
          <div className="markdown-body mt-3">
            <ReactMarkdown
              components={markdownComponents}
              urlTransform={transformMarkdownUrl}
            >
              {report.report_text}
            </ReactMarkdown>
          </div>
        </section>
      )}
    </article>
  )
}
