// Portable test entry point (same pattern as upstream bootstrap skills):
// discover *.test.mjs with Node APIs and pass explicit paths to node --test,
// so Windows shells and CI runners behave identically.
import fs from 'node:fs'
import path from 'node:path'
import { spawnSync } from 'node:child_process'
import { fileURLToPath } from 'node:url'

const repoRoot = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..', '..', '..')
const testsDir = path.join(repoRoot, 'skills', 'github-repo-hardening', 'tests')

export function discoverTestFiles(directory) {
  if (!fs.existsSync(directory)) return []
  return fs
    .readdirSync(directory, { withFileTypes: true })
    .filter((e) => e.isFile() && e.name.endsWith('.test.mjs'))
    .map((e) => path.join(directory, e.name))
    .sort()
}

export function main() {
  const files = discoverTestFiles(testsDir)
  if (files.length === 0) {
    console.error(`No *.test.mjs files found in ${testsDir}`)
    process.exitCode = 1
    return
  }
  const res = spawnSync(process.execPath, ['--test', ...files], { stdio: 'inherit' })
  process.exitCode = res.status ?? 1
}

main()