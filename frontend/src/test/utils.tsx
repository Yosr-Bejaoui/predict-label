import type { ReactElement } from 'react'
import { act, render } from '@testing-library/react'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { MemoryRouter } from 'react-router-dom'
import i18n, { type AppLanguage } from '../i18n'

export const makeClient = () => new QueryClient({ defaultOptions: { queries: { retry: false } } })

type RenderOptions = {
  lang?: AppLanguage
  initialEntries?: string[]
}

export async function renderWithLanguage(ui: ReactElement, options: RenderOptions = {}) {
  const { lang } = options
  if (lang) {
    await act(async () => {
      await i18n.changeLanguage(lang)
    })
  }
  return render(
    <QueryClientProvider client={makeClient()}>
      <MemoryRouter initialEntries={options.initialEntries}>{ui}</MemoryRouter>
    </QueryClientProvider>,
  )
}

export function renderWithProviders(ui: ReactElement, options: RenderOptions = {}) {
  return render(
    <QueryClientProvider client={makeClient()}>
      <MemoryRouter initialEntries={options.initialEntries}>{ui}</MemoryRouter>
    </QueryClientProvider>,
  )
}
