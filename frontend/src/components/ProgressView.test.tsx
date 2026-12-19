import { render, screen } from '@testing-library/react'
import ProgressView from './ProgressView'

it('shows the generic and backend error messages with a Try again button when failed', () => {
  render(
    <ProgressView
      status='failed'
      error='Scan failed (RuntimeError)'
      timedOut={false}
      onRetry={() => {}}
    />,
  )
  expect(screen.getByText('Something went wrong. Please try again.')).toBeInTheDocument()
  expect(screen.getByText('Scan failed (RuntimeError)')).toBeInTheDocument()
  expect(screen.getByRole('button', { name: 'Try again' })).toBeInTheDocument()
})

it('shows the timeout message', () => {
  render(<ProgressView status='scanning' timedOut={true} onRetry={() => {}} />)
  expect(screen.getByText('This is taking too long. Please try again.')).toBeInTheDocument()
})

it('marks the current step', () => {
  render(<ProgressView status='scanning' timedOut={false} onRetry={() => {}} />)
  expect(screen.getByText(/Checking accessibility/)).toHaveAttribute('aria-current', 'step')
})