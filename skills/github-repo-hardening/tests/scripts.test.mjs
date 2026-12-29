import { test } from 'node:test'
import assert from 'node:assert/strict'
import { spawnSync } from 'node:child_process'
import { join } from 'node:path'
import { fileURLToPath } from 'node:url'

const skillDir = join(fileURLToPath(new URL('.', import.meta.url)), '..', '..')

for (const script of ['lib.mjs', 'harden.mjs', 'run-tests.mjs']) {
  test(`${script} parses (node --check)`, () => {
    const res = spawnSync(process.execPath, ['--check', join(skillDir, 'scripts', script)], { encoding: 'utf8' })
    assert.equal(res.status, 0, res.stderr)
  })
}