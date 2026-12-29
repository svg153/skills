import { test } from 'node:test'
import assert from 'node:assert/strict'
import { buildPlan, verifyAuthorization, classify, planOperation } from '../scripts/lib.mjs'

const config = { repo: 'demo', owner: 'svg153', ciCheckName: 'verify' }
const discovery = [
  { module: 'ci', path: '.github/workflows/ci.yml', managed: true, exists: false, contentMatchesManaged: false },
  { module: 'meta', path: 'CODEOWNERS', managed: true, exists: true, contentMatchesManaged: true },
  { module: 'templates', path: '.github/PULL_REQUEST_TEMPLATE.md', managed: true, exists: true, contentMatchesManaged: false },
  { module: 'media', path: 'README.md', managed: false, exists: false, contentMatchesManaged: false },
]

test('plan is deterministic: same config+discovery → same authorization', () => {
  const a = buildPlan(config, discovery)
  const b = buildPlan(config, discovery)
  assert.equal(a.authorization.value, b.authorization.value)
})

test('authorization invalidates when discovery changes', () => {
  const a = buildPlan(config, discovery)
  const changed = discovery.map((d) => ({ ...d, exists: !d.exists }))
  const b = buildPlan(config, changed)
  assert.notEqual(a.authorization.value, b.authorization.value)
  assert.equal(verifyAuthorization(a, b.authorization.value), false)
})

test('verifyAuthorization accepts only the exact current value', () => {
  const plan = buildPlan(config, discovery)
  assert.equal(verifyAuthorization(plan, plan.authorization.value), true)
  assert.equal(verifyAuthorization(plan, 'stale-value'), false)
  assert.equal(verifyAuthorization(plan, undefined), false)
})

test('classification rules', () => {
  assert.equal(classify(false, false), 'missing')
  assert.equal(classify(true, true), 'matches')
  assert.equal(classify(true, false), 'differs')
})

test('api entries carry the api flag into the plan', () => {
  const apiDiscovery = [{ module: 'protection', path: 'branch-protection', managed: true, exists: false, contentMatchesManaged: false, api: true }]
  const plan = buildPlan(config, apiDiscovery)
  assert.equal(plan.entries[0].api, true)
  assert.equal(plan.entries[0].operation, 'create')
})

test('operations never include delete; unmanaged skips', () => {
  assert.equal(planOperation('missing', true), 'create')
  assert.equal(planOperation('matches', true), 'skip')
  assert.equal(planOperation('differs', true), 'replace')
  assert.equal(planOperation('missing', false), 'skip')
  const plan = buildPlan(config, discovery)
  for (const e of plan.entries) {
    assert.ok(['create', 'replace', 'skip'].includes(e.operation), `unexpected op ${e.operation}`)
  }
})