import ar from './ar.json'
import en from './en.json'
import fr from './fr.json'

function flattenKeys(obj: Record<string, unknown>, prefix = ''): string[] {
  return Object.entries(obj).flatMap(([k, v]) => {
    const key = prefix ? `${prefix}.${k}` : k
    return v && typeof v === 'object' && !Array.isArray(v)
      ? flattenKeys(v as Record<string, unknown>, key)
      : [key]
  })
}

it('keeps en, fr, and ar translation keys identical', () => {
  const enKeys = flattenKeys(en).sort()
  const frKeys = flattenKeys(fr).sort()
  const arKeys = flattenKeys(ar).sort()

  expect(frKeys).toEqual(enKeys)
  expect(arKeys).toEqual(enKeys)
})
