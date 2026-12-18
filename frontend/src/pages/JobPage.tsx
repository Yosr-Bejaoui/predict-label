import { useEffect, useRef } from 'react'
import { useNavigate, useParams } from 'react-router-dom'
import { useTranslation } from 'react-i18next'
import { useJob } from '../hooks/useJob'
import ProgressView from '../components/ProgressView'
import ReportView from '../components/ReportView'
import { getApiErrorTranslationKey } from '../api/client'

export default function JobPage() {
  const { jobId = '' } = useParams()
  const { t } = useTranslation()
  const navigate = useNavigate()
  const headingRef = useRef<HTMLHeadingElement>(null)

  useEffect(() => {
    document.title = t('pages.job.title')
  }, [t])

  const { data, error, timedOut } = useJob(jobId)
  const showReport = data?.status.status === 'done' && Boolean(data.report)

  useEffect(() => {
    if (!showReport) {
      headingRef.current?.focus()
    }
  }, [jobId, showReport])

  const retry = () => navigate('/')

  if (error) {
    return (
      <div className='mx-auto max-w-md space-y-4 p-6'>
        <h1 ref={headingRef} tabIndex={-1} className='text-2xl font-bold'>
          {t('pages.job.heading')}
        </h1>
        <div role='alert' className='space-y-3'>
          <p>{t(getApiErrorTranslationKey(error))}</p>
          <button type='button' onClick={retry} className='min-h-[44px] rounded border px-4 py-2'>
            {t('progress.tryAgain')}
          </button>
        </div>
      </div>
    )
  }
  return (
    <>
      {!showReport && (
        <h1 ref={headingRef} tabIndex={-1} className='mx-auto max-w-md px-6 pt-6 text-2xl font-bold'>
          {t('pages.job.heading')}
        </h1>
      )}
      <ProgressView status={data?.status.status} timedOut={timedOut} onRetry={retry} />
      {data?.status.status === 'done' && data.report && <ReportView report={data.report} />}
    </>
  )
}