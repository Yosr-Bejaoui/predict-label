import { http, HttpResponse } from 'msw'
import { server } from '../mocks/server'
import { getResult } from './client'

const failWith = (status: number) =>
  server.use(http.get('*/result/:id', () => HttpResponse.json({ detail: 'x' }, { status })))

it('maps 404', async () => {
  failWith(404)
  await expect(getResult('x')).rejects.toMatchObject({ kind: 'not_found' })
})

it('maps 429', async () => {
  failWith(429)
  await expect(getResult('x')).rejects.toMatchObject({ kind: 'rate_limited' })
})

it('maps network errors', async () => {
  server.use(http.get('*/result/:id', () => HttpResponse.error()))
  await expect(getResult('x')).rejects.toMatchObject({ kind: 'network' })
})