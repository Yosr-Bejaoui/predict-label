import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { BrowserRouter, Route, Routes } from 'react-router-dom'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import '@fontsource/noto-sans-arabic/400.css'
import '@fontsource/noto-sans-arabic/600.css'
import '@fontsource/noto-sans-arabic/700.css'
import './index.css'
import './i18n'
import SubmitPage from './pages/SubmitPage'
import JobPage from './pages/JobPage'
import Layout from './components/Layout'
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
            <Route element={<Layout />}>
            <Route path="/" element={<SubmitPage />} />
            <Route path="/jobs/:jobId" element={<JobPage />} />
            </Route>
          </Routes>
        </BrowserRouter>
      </QueryClientProvider>
    </StrictMode>,
  )
}

start()