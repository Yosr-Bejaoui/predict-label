import { useTranslation } from 'react-i18next'

const STEPS = ['queued', 'crawling', 'scanning', 'generating_report', 'done', 'failed']

type Props = {
  status?: string
  error: string | null
  timedOut: boolean
  onRetry: () => void
}

export default function ProgressView({ status, error, timedOut, onRetry }: Props) {
  const { t } = useTranslation()
  return (
    <div aria-live='polite' aria-atomic='true' className='mx-auto max-w-md space-y-4 p-6'>
      <ol aria-label={t('progress.stepsLabel')} className='space-y-2'>
        {STEPS.map((s) => (
          <li key={s} aria-current={s === status ? 'step' : undefined} className={s === status ? 'font-bold' : 'text-gray-700'}>
            {s === status && <span aria-hidden="true" className="me-1 inline-block rtl:rotate-180">→</span>}{t(`status.${s}`)}
          </li>
        ))}
      </ol>
      {status === 'failed' && (
        <div>
          <p>{error}</p>
          <button type='button' onClick={onRetry} className='mt-2 min-h-[44px] rounded border px-4 py-2'>{t('progress.tryAgain')}</button>
        </div>
      )}
      {timedOut && (
        <div>
          <p>{t('progress.timeout')}</p>
          <button type='button' onClick={onRetry} className='mt-2 min-h-[44px] rounded border px-4 py-2'>{t('progress.tryAgain')}</button>
        </div>
      )}
    </div>
  )
}