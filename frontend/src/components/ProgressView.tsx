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
    <div aria-live='polite' className='mx-auto max-w-md space-y-4 p-6'>
      <ol className='space-y-2'>
        {STEPS.map((s) => (
          <li key={s} aria-current={s === status ? 'step' : undefined} className={s === status ? 'font-bold' : 'text-gray-700'}>
            {s === status ? '→ ' : ''}{t(`status.${s}`)}
          </li>
        ))}
      </ol>
      {status === 'failed' && (
        <div>
          <p>{error}</p>
          <button type='button' onClick={onRetry}>{t('progress.tryAgain')}</button>
        </div>
      )}
      {timedOut && (
        <div>
          <p>{t('progress.timeout')}</p>
          <button type='button' onClick={onRetry}>{t('progress.tryAgain')}</button>
        </div>
      )}
    </div>
  )
}