import { act, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { axe } from 'jest-axe'
import { http, HttpResponse } from 'msw'
import SubmitPage from './SubmitPage'
import i18n from '../i18n'
import { server } from '../mocks/server'
import { renderWithLanguage, renderWithProviders } from '../test/utils'

it('shows an error for an invalid URL', async () => {
  const user = userEvent.setup()
  renderWithProviders(<SubmitPage />)
  await user.type(screen.getByLabelText('Website address'), 'abc')
  await user.click(screen.getByRole('button', { name: 'Analyze' }))
  expect(screen.getByRole('alert')).toHaveTextContent('http://')
})

it('shows no error for a valid URL', async () => {
  const user = userEvent.setup()
  renderWithProviders(<SubmitPage />)
  await user.type(screen.getByLabelText('Website address'), 'https://example.com')
  await user.click(screen.getByRole('button', { name: 'Analyze' }))
  expect(screen.queryByRole('alert')).not.toBeInTheDocument()
})

it('has no accessibility violations', async () => {
  const { container } = renderWithProviders(<SubmitPage />)
  const results = await axe(container)
  expect(results.violations).toEqual([])
})

it('defaults the report language to Arabic and submits the user-selected language', async () => {
  const submittedLanguages: string[] = []
  server.use(
    http.post('*/analyze', async ({ request }) => {
      const body = await request.json() as { language: string }
      submittedLanguages.push(body.language)
      return HttpResponse.json({ job_id: 'job1' }, { status: 202 })
    }),
  )
  const user = userEvent.setup()
  await renderWithLanguage(<SubmitPage />, { lang: 'ar' })

  const languageSelect = screen.getByLabelText('لغة التقرير')
  const submitButton = screen.getByRole('button', { name: 'تحليل' })
  expect(languageSelect).toHaveValue('ar')

  await user.type(screen.getByRole('textbox'), 'https://example.com')
  await user.click(submitButton)
  await waitFor(() => expect(submittedLanguages).toEqual(['ar']))

  await waitFor(() => expect(submitButton).toBeEnabled())
  await user.selectOptions(languageSelect, 'en')
  await user.click(submitButton)
  await waitFor(() => expect(submittedLanguages).toEqual(['ar', 'en']))

  await act(async () => {
    await i18n.changeLanguage('en')
  })
})

it('defaults the report language to English for an unsupported UI language', async () => {
  await act(async () => {
    await i18n.changeLanguage('de')
  })
  renderWithProviders(<SubmitPage />)

  expect(screen.getByLabelText('Report language')).toHaveValue('en')

  await act(async () => {
    await i18n.changeLanguage('en')
  })
})