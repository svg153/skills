import { test } from 'node:test'
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { join } from 'node:path'
import { fileURLToPath } from 'node:url'
import { renderTemplate } from '../scripts/lib.mjs'

const tplDir = join(fileURLToPath(new URL('.', import.meta.url)), '..', 'assets', 'templates')
const read = (f) => readFileSync(join(tplDir, f), 'utf8')

test('CODEOWNERS renders owner', () => {
  const out = renderTemplate(read('CODEOWNERS'), { owner: 'svg153' })
  assert.match(out, /\* @svg153/)
})

test('ci.yml renders node version and keeps job name stable for protection', () => {
  const out = renderTemplate(read('ci.yml'), { node_version: '22' })
  assert.match(out, /node-version: 22/)
  assert.match(out, /name: verify/)
})

test('codeql renders language', () => {
  const out = renderTemplate(read('codeql.yml'), { codeql_language: 'python' })
  assert.match(out, /languages: python/)
})

test('unknown placeholders are left untouched (no silent corruption)', () => {
  const out = renderTemplate('x {{unknown_var}} y', {})
  assert.equal(out, 'x {{unknown_var}} y')
})