import { screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { axe } from 'jest-axe'
import SubmitPage from './SubmitPage'
import { renderWithProviders } from '../test/utils'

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