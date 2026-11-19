import { setupWorker } from 'msw/browser'
import { handlers, setScenario, type Scenario } from './handlers'
import { scenarios } from './fixtures'

export const worker = setupWorker(...handlers)
const wanted = new URLSearchParams(location.search).get('mock')
if (wanted && wanted in scenarios) setScenario(wanted as Scenario)