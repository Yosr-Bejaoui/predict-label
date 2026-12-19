import { useMemo, useState } from 'react'
import { useTranslation } from 'react-i18next'
import ReactMarkdown, { type Components } from 'react-markdown'
import remarkGfm from 'remark-gfm'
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
  h1: ({ children }) => <h2 className="report-document-title">{children}</h2>,
  h2: ({ children }) => <h3>{children}</h3>,
  h3: ({ children }) => <h4>{children}</h4>,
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

type Props = {
  report: Report
  pdfDownloadUrl?: string
}

export default function ReportView({ report, pdfDownloadUrl }: Props) {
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
  const pdfUrl = report.pdf_url ?? pdfDownloadUrl
  const toggleExpanded = (checkId: string) => {
    setExpanded((current) => {
      const next = new Set(current)
      if (next.has(checkId)) next.delete(checkId)
      else next.add(checkId)
      return next
    })
  }

  return (
    <article lang={report.language} dir={dir} className="report-dashboard">
      <header className="report-hero">
        <div className="report-hero-top">
          <div className="report-hero-copy">
            <h1>{t('report.heading')}</h1>
            <p className="report-limit-note">{t('report.limitNote')}</p>
          </div>
          <div className="report-export">
            {pdfUrl ? (
              <a className="report-download" href={pdfUrl}>
                <svg aria-hidden="true" viewBox="0 0 20 20" fill="none"><path d="M10 2.5v9m0 0 3.5-3.5M10 11.5 6.5 8M3.5 13v3.5h13V13" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round" /></svg>
                {t('report.pdf.download')}
              </a>
            ) : (
              <button type="button" disabled aria-describedby="pdf-disabled" className="report-download report-download-disabled">
                <svg aria-hidden="true" viewBox="0 0 20 20" fill="none"><path d="M10 2.5v9m0 0 3.5-3.5M10 11.5 6.5 8M3.5 13v3.5h13V13" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round" /></svg>
                {t('report.pdf.download')}
              </button>
            )}
            {!pdfUrl && <p id="pdf-disabled" className="report-export-note">{t('report.pdf.unavailable')}</p>}
          </div>
        </div>
        <dl className="report-metadata">
          <div className="report-meta-url"><dt>{t('report.meta.url')}</dt><dd className="break-all"><bdi dir="ltr">{normalized.url}</bdi></dd></div>
          <div><dt>{t('report.meta.scanDate')}</dt><dd>{date}</dd></div>
          <div><dt>{t('report.meta.pagesScanned')}</dt><dd>{normalized.pages_scanned}</dd></div>
          <div><dt>{t('report.meta.reportLanguage')}</dt><dd><bdi dir="ltr">{report.language.toUpperCase()}</bdi></dd></div>
        </dl>
      </header>

      <section aria-labelledby="summary-heading" className="report-summary">
        <div className="report-section-heading">
          <div>
            <h2 id="summary-heading">{t('report.summary.heading')}</h2>
          </div>
        </div>
        <dl className="report-stat-grid">
          {(Object.keys(counts) as CheckResult['status'][]).map((status) => (
            <div key={status} className={`report-stat report-stat-${status}`}>
              <dt><span className="report-stat-icon" aria-hidden="true">{statusIcon[status]}</span>{t(`report.status.${status}`)}</dt>
              <dd>{counts[status]}</dd>
            </div>
          ))}
        </dl>
      </section>

      <section aria-labelledby="rules-heading" className="report-findings">
        <div className="report-section-heading report-findings-heading">
          <div>
            <h2 id="rules-heading">{t('report.rules.heading')}</h2>
          </div>
          <p aria-live="polite" className="report-result-count">
            {t('report.rules.showingCount', { visible: visibleChecks.length, total: normalized.checks.length })}
          </p>
        </div>

        <div className="report-filter-panel">
          <label className="report-filter-field">{t('report.filters.status')} <select className="report-filter-control" value={statusFilter} onChange={(event) => setStatusFilter(event.target.value)}>
            <option value="all">{t('report.filters.all')}</option>
            {(['fail', 'needs-review', 'pass', 'not-applicable', 'not-checked'] as CheckResult['status'][]).map((status) =>
              <option key={status} value={status}>{t(`report.status.${status}`)}</option>)}
          </select></label>
          <label className="report-filter-field">{t('report.filters.level')} <select className="report-filter-control" value={levelFilter} onChange={(event) => setLevelFilter(event.target.value)}>
            <option value="all">{t('report.filters.all')}</option><option value="A">A</option><option value="AA">AA</option><option value="AAA">AAA</option>
          </select></label>
          <label className="report-filter-field report-search-field">{t('report.filters.search')}
            <span className="report-search-control">
              <svg aria-hidden="true" viewBox="0 0 20 20" fill="none"><circle cx="8.7" cy="8.7" r="5.8" stroke="currentColor" strokeWidth="1.5" /><path d="m13 13 4.2 4.2" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" /></svg>
              <input type="search" dir="auto" className="report-filter-control" value={search} onChange={(event) => setSearch(event.target.value)} />
            </span>
          </label>
          <label className="report-required-toggle"><input type="checkbox" checked={requiredOnly} onChange={(event) => setRequiredOnly(event.target.checked)} /> <span>{t('report.filters.requiredOnly')}</span></label>
        </div>

        <div className="report-table-wrap">
          <table className="report-table">
            <caption className="sr-only">{t('report.table.caption')}</caption>
            <thead><tr><th scope="col">{t('report.table.rule')}</th><th scope="col">{t('report.table.level')}</th><th scope="col">{t('report.table.status')}</th><th scope="col">{t('report.table.confidence')}</th></tr></thead>
            <tbody>
              {visibleChecks.map((check) => {
                const rule = ruleById.get(check.check_id)
                const isExpanded = expanded.has(check.check_id)
                const confLabel = t(`report.confidence.${confidenceKey(check.confidence)}`)
                const confidencePercent = Math.round(check.confidence * 100)
                return [
                  <tr key={check.check_id} className="report-finding-row">
                    <th scope="row" className="report-rule-cell">
                      <button
                        type="button"
                        aria-expanded={isExpanded}
                        aria-controls={`details-${check.check_id}`}
                        onClick={() => toggleExpanded(check.check_id)}
                        className="report-rule-toggle"
                      >
                        <span className={`report-expand-icon ${isExpanded ? 'report-expand-open' : ''}`} aria-hidden="true">
                          <svg viewBox="0 0 16 16" fill="none"><path d="m5.5 3.5 4.5 4.5-4.5 4.5" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" /></svg>
                        </span>
                        <span className="report-rule-text"><bdi dir="ltr">{check.wcag_criterion}</bdi><bdi dir="auto">{rule?.name ?? check.check_id}</bdi></span>
                      </button>
                    </th>
                    <td className="report-level-cell"><span className="report-level-badge">{check.level}</span></td>
                    <td className="report-status-cell"><span className={`report-status-badge report-status-${check.status}`}><span aria-hidden="true">{statusIcon[check.status]}</span>{t(`report.status.${check.status}`)}</span></td>
                    <td className="report-confidence-cell">
                      <span className="report-confidence-label">{confLabel} <bdi dir="ltr">({check.confidence.toFixed(2)})</bdi></span>
                      <span className="report-confidence-track" aria-hidden="true"><span style={{ width: `${confidencePercent}%` }} /></span>
                    </td>
                  </tr>,
                  <tr
                    key={`${check.check_id}-details`}
                    id={`details-${check.check_id}`}
                    hidden={!isExpanded}
                    className="report-detail-row"
                  >
                    <td colSpan={4}>
                      <div className="report-detail-content">
                        <div className="report-evidence">
                          <strong>{t('report.details.evidence')}</strong>
                          {check.evidence ? (
                            <div className="markdown-body report-evidence-markdown" dir="auto">
                              <ReactMarkdown
                                components={markdownComponents}
                                remarkPlugins={[remarkGfm]}
                                urlTransform={transformMarkdownUrl}
                              >
                                {check.evidence}
                              </ReactMarkdown>
                            </div>
                          ) : (
                            <span>{t('report.details.noEvidence')}</span>
                          )}
                        </div>
                        <div className="report-detail-meta">
                          <p><strong>{t('report.details.sources')}</strong><span>{check.sources?.length ? <bdi dir="ltr">{check.sources.join(', ')}</bdi> : t('report.details.noSources')}</span></p>
                          <p><strong>{t('report.details.confidence')}</strong><span>{confLabel}</span></p>
                        </div>
                      </div>
                    </td>
                  </tr>,
                ]
              })}
            </tbody>
          </table>
        </div>
        {visibleChecks.length === 0 && <p className="report-empty">{t('report.empty')}</p>}
      </section>

      {optionalChecks.length > 0 && (
        <details className="report-optional">
          <summary>{t('report.optional.summary')}</summary>
          <p>{t('report.optional.aaaRules')}: <bdi dir="ltr">{optionalChecks.map((check) => check.wcag_criterion).join(', ')}</bdi></p>
        </details>
      )}

      {report.report_text && (
        <section aria-label={t('report.generatedHeading')} className="report-generated">
          <div className="markdown-body report-markdown">
            <ReactMarkdown
              components={markdownComponents}
              remarkPlugins={[remarkGfm]}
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
