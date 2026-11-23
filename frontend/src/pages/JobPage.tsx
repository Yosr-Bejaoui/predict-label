import { useNavigate, useParams } from 'react-router-dom'
import { useTranslation } from 'react-i18next'
import { useJob } from '../hooks/useJob'
import ProgressView from '../components/ProgressView'
import ReportView from '../components/ReportView'

export default function JobPage() {
  const { jobId = '' } = useParams()
  const { t } = useTranslation()
  const navigate = useNavigate()
  const { data, error, timedOut } = useJob(jobId)
  const retry = () => navigate('/')

  if (error) {
    return (
      <div role='alert' className='p-6'>
        <p>{error.message}</p>
        <button type='button' onClick={retry}>{t('progress.tryAgain')}</button>
      </div>
    )
  }
  return (
    <>
      <ProgressView status={data?.status.status} error={data?.status.error ?? null} timedOut={timedOut} onRetry={retry} />
      {data?.status.status === 'done' && data.report && <ReportView report={data.report} />}
    </>
  )
}