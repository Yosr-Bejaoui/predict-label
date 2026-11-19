import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { BrowserRouter, Route, Routes } from 'react-router-dom'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import './index.css'
import './i18n'
import SubmitPage from './pages/SubmitPage'
import JobPage from './pages/JobPage'
const queryClient = new QueryClient()
async function start() {
  if (import.meta.env.DEV && new URLSearchParams(location.search).has('mock')) {
    console.log('starting MSW...')
    const { worker } = await import('./mocks/browser')
    await worker.start({ onUnhandledFrame: 'bypass' })
    console.log('MSW started')
  }

  createRoot(document.getElementById('root')!).render(
    <StrictMode>
      <QueryClientProvider client={queryClient}>
        <BrowserRouter>
          <Routes>
            <Route path='/' element={<SubmitPage />} />
            <Route path='/jobs/:jobId' element={<JobPage />} />
          </Routes>
        </BrowserRouter>
      </QueryClientProvider>
    </StrictMode>,
  )
}

start()