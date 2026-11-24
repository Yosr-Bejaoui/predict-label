import { http, HttpResponse } from 'msw'
import { scenarios } from './fixtures'

export type Scenario = keyof typeof scenarios
let current: Scenario = 'progress'
let calls = 0

export const setScenario = (s: Scenario) => { current = s; calls = 0 }
export const getCalls = () => calls

export const handlers = [
  http.post('*/analyze', () => {
    calls = 0
    return HttpResponse.json({ job_id: 'job1' }, { status: 202 })
  }),
  http.get('*/result/:jobId', () => {
    const list = scenarios[current]
    const item = list[Math.min(calls, list.length - 1)]
    calls += 1
    return HttpResponse.json(item)
  }),
]