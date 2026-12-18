import { screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { axe } from 'jest-axe'
import LanguageSelector from './LanguageSelector'
import { LANG_STORAGE_KEY } from '../i18n'
import { renderWithProviders } from '../test/utils'

describe('LanguageSelector', () => {
  it('updates html lang, dir, and localStorage when switching languages', async () => {
    const user = userEvent.setup()
    const { container } = renderWithProviders(<LanguageSelector />)

    const select = screen.getByLabelText('Interface language')
    await user.selectOptions(select, 'ar')

    expect(document.documentElement.lang).toBe('ar')
    expect(document.documentElement.dir).toBe('rtl')
    expect(localStorage.getItem(LANG_STORAGE_KEY)).toBe('ar')

    await user.selectOptions(screen.getByLabelText('لغة الواجهة'), 'en')
    expect(document.documentElement.lang).toBe('en')
    expect(document.documentElement.dir).toBe('ltr')
    expect(localStorage.getItem(LANG_STORAGE_KEY)).toBe('en')

    expect((await axe(container)).violations).toEqual([])
  })
})
