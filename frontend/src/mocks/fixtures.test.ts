import Ajv from 'ajv'
import addFormats from 'ajv-formats'
import schema from '../api/schema.json'
import { scenarios } from './fixtures'

const ajv = new Ajv({ strict: false })
addFormats(ajv)
const validate = ajv.compile({ $defs: schema.$defs, $ref: '#/$defs/JobResult' })

describe.each(Object.entries(scenarios))('scenario %s', (_name, list) => {
  it('every response matches the JobResult schema', () => {
    for (const item of list) {
      expect(validate(item), JSON.stringify(validate.errors)).toBe(true)
    }
  })
})