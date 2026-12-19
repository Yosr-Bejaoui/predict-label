import { useTranslation } from 'react-i18next'
import type { Ref } from 'react'

const STEPS = ['queued', 'crawling', 'scanning', 'generating_report'] as const

type Props = {
  status?: string
  error?: string | null
  timedOut: boolean
  onRetry: () => void
  headingRef?: Ref<HTMLHeadingElement>
}

export default function ProgressView({ status, error, timedOut, onRetry, headingRef }: Props) {
  const { t } = useTranslation()
  const activeIndex = STEPS.indexOf(status as (typeof STEPS)[number])
  const currentIndex = status === 'done' ? STEPS.length : Math.max(activeIndex, 0)
  const isFailed = status === 'failed'
  const isDone = status === 'done'
  const stageHeading = t(`progress.stageHeading.${isFailed ? 'failed' : isDone ? 'done' : STEPS[currentIndex]}`)

  return (
    <section aria-label={t('progress.stepsLabel')} className="analysis-shell">
      <div className={`analysis-card ${isFailed ? 'analysis-card-failed' : ''}`}>
        <div className="analysis-topline">
          <span className="analysis-live-dot" aria-hidden="true" />
          <span>{t(isFailed ? 'progress.failedEyebrow' : isDone ? 'progress.done' : 'progress.liveEyebrow')}</span>
        </div>

        <div className="analysis-main">
          <div className={`analysis-visual ${isFailed || isDone ? 'analysis-visual-static' : ''}`} aria-hidden="true">
            <div className="scan-orbit scan-orbit-outer" />
            <div className="scan-orbit scan-orbit-inner" />
            <div className="scan-core">
              {isFailed ? (
                <svg viewBox="0 0 32 32" fill="none"><path d="m10 10 12 12m0-12L10 22" stroke="currentColor" strokeWidth="2.4" strokeLinecap="round" /></svg>
              ) : isDone ? (
                <svg viewBox="0 0 32 32" fill="none"><path d="m8 16 5.2 5.2L24 10.5" stroke="currentColor" strokeWidth="2.4" strokeLinecap="round" strokeLinejoin="round" /></svg>
              ) : (
                <svg viewBox="0 0 32 32" fill="none"><circle cx="14" cy="14" r="8" stroke="currentColor" strokeWidth="2" /><path d="m20 20 6 6M10 14h8m-4-4v8" stroke="currentColor" strokeWidth="2" strokeLinecap="round" /></svg>
              )}
            </div>
            <span className="orbit-point orbit-point-one" />
            <span className="orbit-point orbit-point-two" />
          </div>

          <div className="analysis-copy" aria-live="polite" aria-atomic="true">
            <p className="analysis-count">
              {isFailed
                ? t('status.failed')
                : t('progress.stageCount', { current: Math.min(currentIndex + 1, STEPS.length), total: STEPS.length })}
            </p>
            {isDone ? <h2>{stageHeading}</h2> : <h1 ref={headingRef}>{stageHeading}</h1>}
            <p className="analysis-description">
              {t(isFailed
                ? 'progress.failedDescription'
                : `progress.stageCopy.${isDone ? 'done' : STEPS[currentIndex]}`)}
            </p>
          </div>
        </div>

        {!isFailed && (
          <div className="analysis-progress">
            <div className="analysis-progress-track" aria-hidden="true">
              <span style={{ width: `${(currentIndex / STEPS.length) * 100}%` }} />
            </div>
            <ol className="analysis-steps">
              {STEPS.map((step, index) => {
                const isCurrent = index === currentIndex && !isDone
                const isComplete = index < currentIndex || isDone
                return (
                  <li
                    key={step}
                    aria-current={isCurrent ? 'step' : undefined}
                    className={`analysis-step ${isCurrent ? 'analysis-step-current' : ''} ${isComplete ? 'analysis-step-complete' : ''}`}
                  >
                    <span className="step-marker" aria-hidden="true">
                      {isComplete ? '✓' : isCurrent ? <span className="step-marker-pulse" /> : null}
                    </span>
                    {t(`status.${step}`)}
                  </li>
                )
              })}
            </ol>
          </div>
        )}

        {(isFailed || timedOut) && (
          <div className="analysis-alert" role="alert">
            <div>
              <h2>{t(isFailed ? 'apiErrors.other' : 'apiErrors.timeout')}</h2>
              {isFailed && error && <p className="break-words">{error}</p>}
            </div>
            <button type="button" onClick={onRetry} className="retry-button">{t('progress.tryAgain')}</button>
          </div>
        )}
      </div>
    </section>
  )
}