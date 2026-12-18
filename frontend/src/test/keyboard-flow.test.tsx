import { screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { Route, Routes } from 'react-router-dom'
import Layout from '../components/Layout'
import { setScenario } from '../mocks/handlers'
import JobPage from '../pages/JobPage'
import SubmitPage from '../pages/SubmitPage'
import { renderWithLanguage } from './utils'

it('completes the full user flow using keyboard only', async () => {
  const user = userEvent.setup()
  await renderWithLanguage(
    <Routes>
      <Route element={<Layout />}>
        <Route path='/' element={<SubmitPage />} />
        <Route path='/jobs/:jobId' element={<JobPage />} />
      </Route>
    </Routes>,
    { lang: 'en', initialEntries: ['/'] },
  )

  // 1. Focus moves to main heading on initial load
  expect(screen.getByRole('heading', { level: 1 })).toHaveFocus()

  // 2. Shift+Tab backwards reaches LanguageSelector then Skip link
  await user.tab({ shift: true })
  expect(screen.getByLabelText('Interface language')).toHaveFocus()

  await user.tab({ shift: true })
  expect(screen.getByRole('link', { name: 'Skip to main content' })).toHaveFocus()

  // 3. Tab forward to URL input and submit empty -> focus moves to error summary
  await user.tab()
  await user.tab()
  const urlInput = screen.getByLabelText('Website address')
  expect(urlInput).toHaveFocus()
  await user.keyboard('{Enter}')

  const errorSummary = await screen.findByRole('alert')
  expect(errorSummary).toHaveFocus()

  // 4. Tab into error summary link, then to URL input, type URL, and submit via Enter
  await user.tab()
  expect(screen.getByRole('link', { name: /Enter a full address/ })).toHaveFocus()

  await user.tab()
  expect(urlInput).toHaveFocus()
  setScenario('mixed')
  await user.keyboard('https://example.com{Enter}')

  // 5. Navigates to JobPage and renders the report
  await waitFor(() => {
    expect(screen.getByRole('heading', { level: 1, name: 'Accessibility report' })).toBeInTheDocument()
  })

  // 6. Keyboard toggle an expandable report row
  const expandBtn = screen.getAllByRole('button', { name: /\d+\.\d+\.\d+/ })[0]
  expandBtn.focus()
  expect(expandBtn).toHaveFocus()
  await user.keyboard('{Enter}')
  expect(expandBtn).toHaveAttribute('aria-expanded', 'true')
})
