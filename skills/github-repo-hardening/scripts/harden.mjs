#!/usr/bin/env node
// github-repo-hardening executor: read-only discovery → JSON plan → authorized apply.
// Usage:
//   node scripts/harden.mjs --config hardening.json --mode plan
//   node scripts/harden.mjs --config hardening.json --mode apply --authorize <sha256>
// See references/execution-safety.md. Never deletes resources.
import { readFileSync, writeFileSync, existsSync, mkdirSync, readdirSync } from 'node:fs'
import { join, dirname } from 'node:path'
import { fileURLToPath } from 'node:url'
import { execFileSync } from 'node:child_process'
import { MODULES, buildPlan, renderTemplate, verifyAuthorization } from './lib.mjs'

const SKILL_DIR = dirname(dirname(fileURLToPath(import.meta.url)))
const TEMPLATES = join(SKILL_DIR, 'assets', 'templates')

function arg(name) {
  const i = process.argv.indexOf(`--${name}`)
  return i >= 0 ? process.argv[i + 1] : undefined
}

function gh(args) {
  return execFileSync('gh', args, { encoding: 'utf8', stdio: ['ignore', 'pipe', 'pipe'], shell: process.platform === 'win32' })
}

function ghJson(args) {
  try {
    return { ok: true, value: JSON.parse(gh(args)) }
  } catch (e) {
    return { ok: false, error: String(e.message || e).slice(0, 200) }
  }
}

const configPath = arg('config')
const mode = arg('mode') ?? 'plan'
const authorize = arg('authorize')
if (!configPath || !['plan', 'apply'].includes(mode)) {
  console.error('usage: harden.mjs --config <file> --mode plan|apply [--authorize <sha256>]')
  process.exit(2)
}
const config = JSON.parse(readFileSync(configPath, 'utf8'))
const target = config.targetDir ?? '.'
const vars = {
  owner: config.owner,
  repo: config.repo,
  node_version: config.nodeVersion ?? '22',
  codeql_language: config.codeqlLanguage ?? 'javascript-typescript',
}

// Template per module target (relative path → template file or renderer).
const TEMPLATE_FOR = {
  '.github/workflows/ci.yml': 'ci.yml',
  '.github/workflows/release.yml': 'release.yml',
  '.github/workflows/codeql.yml': 'codeql.yml',
  '.github/dependabot.yml': 'dependabot.yml',
  '.github/PULL_REQUEST_TEMPLATE.md': 'PULL_REQUEST_TEMPLATE.md',
  CODEOWNERS: 'CODEOWNERS',
  '.editorconfig': 'editorconfig',
  '.gitattributes': 'gitattributes',
  'CHANGELOG.md': 'CHANGELOG.md',
}

function managedContent(path) {
  const tpl = TEMPLATE_FOR[path]
  if (!tpl) return null
  return renderTemplate(readFileSync(join(TEMPLATES, tpl), 'utf8'), vars)
}

// Read-only discovery.
const workflowsDir = join(target, '.github', 'workflows')
const workflowsHaveCodeql =
  existsSync(workflowsDir) &&
  readdirSync(workflowsDir)
    .filter((f) => f.endsWith('.yml') || f.endsWith('.yaml'))
    .some((f) => readFileSync(join(workflowsDir, f), 'utf8').includes('codeql-action/analyze'))

function leavePaths(modId) {
  return config.modules?.[modId]?.leave ?? []
}

const discovery = []
for (const mod of MODULES) {
  const managed = config.modules?.[mod.id]?.managed === true
  const leave = leavePaths(mod.id)
  for (const path of mod.paths) {
    if (mod.api) {
      // Branch protection state via GET (read-only).
      const branch = config.modules?.[mod.id]?.branch ?? 'main'
      const res = ghJson(['api', `repos/${config.owner}/${config.repo}/branches/${branch}/protection`])
      const exists = res.ok
      const contexts = res.ok ? res.value?.required_status_checks?.contexts ?? [] : []
      const expected = [config.ciCheckName ?? 'verify']
      const matches = exists && expected.every((c) => contexts.includes(c))
      discovery.push({ module: mod.id, path, managed, exists, contentMatchesManaged: matches || leave.includes(path), api: true, decision: leave.includes(path) ? 'leave' : undefined })
      continue
    }
    if (mod.id === 'codeql' && workflowsHaveCodeql) {
      discovery.push({ module: mod.id, path, managed, exists: true, contentMatchesManaged: true })
      continue
    }
    if (mod.id === 'templates' && path.includes('ISSUE_TEMPLATE')) {
      const dir = join(target, '.github', 'ISSUE_TEMPLATE')
      const hasForms = existsSync(dir) && readdirSync(dir).some((f) => f.endsWith('.yml'))
      discovery.push({ module: mod.id, path, managed, exists: hasForms, contentMatchesManaged: hasForms || leave.includes(path) })
      continue
    }
    if (mod.id === 'meta' && path === 'CODEOWNERS') {
      const spots = ['CODEOWNERS', '.github/CODEOWNERS', 'docs/CODEOWNERS']
      const found = spots.some((s) => existsSync(join(target, s)))
      discovery.push({ module: mod.id, path, managed, exists: found, contentMatchesManaged: found || leave.includes(path) })
      continue
    }
    if (mod.detect === 'badge') {
      const readmePath = join(target, 'README.md')
      const exists = existsSync(readmePath)
      const text = exists ? readFileSync(readmePath, 'utf8') : ''
      const hasBadge = exists && /actions\/workflows\/ci\.yml\/badge\.svg/.test(text)
      discovery.push({ module: mod.id, path, managed, exists, contentMatchesManaged: hasBadge || leave.includes(path), detect: 'badge' })
      continue
    }
    const full = join(target, path)
    const exists = existsSync(full)
    const expected = managedContent(path)
    const nl = (t) => t.replace(/\r\n/g, '\n')
    const matches = exists && expected !== null ? nl(readFileSync(full, 'utf8')).trim() === nl(expected).trim() : exists
    discovery.push({ module: mod.id, path, managed, exists, contentMatchesManaged: matches || leave.includes(path), decision: leave.includes(path) ? 'leave' : undefined })
  }
}

const plan = buildPlan(config, discovery)
const report = {
  mode,
  repo: `${config.owner}/${config.repo}`,
  validation: { config: 'ok', schema: 'manual-review' },
  discovery: plan.entries.map(({ module, path, classification }) => ({ module, path, classification })),
  plan: plan.entries,
  authorization: plan.authorization,
  completed: [],
  skipped: [],
  failures: [],
}

if (mode === 'plan') {
  console.log(JSON.stringify(report, null, 2))
  process.exit(0)
}

// apply
if (!verifyAuthorization(plan, authorize)) {
  console.error('REFUSED: --authorize does not match the current plan authorization (stale or wrong value). Re-run plan.')
  process.exit(1)
}
for (const entry of plan.entries) {
  try {
    if (entry.operation === 'skip') {
      report.skipped.push(`${entry.module}:${entry.path}`)
      continue
    }
    if (entry.api) {
      const branch = config.modules?.[config.moduleForApi ?? 'protection']?.branch ?? 'main'
      const body = JSON.stringify({
        required_status_checks: { strict: true, contexts: [config.ciCheckName ?? 'verify'] },
        enforce_admins: false,
        required_pull_request_reviews: null,
        restrictions: null,
      })
      writeFileSync(join(target, '.harden-protection.json'), body)
      gh(['api', `repos/${config.owner}/${config.repo}/branches/${branch}/protection`, '-X', 'PUT', '--input', join(target, '.harden-protection.json')])
      report.completed.push(`${entry.module}:${entry.path}`)
      continue
    }
    const content = managedContent(entry.path)
    if (content === null) {
      report.failures.push(`${entry.module}:${entry.path} no managed template`)
      continue
    }
    const full = join(target, entry.path)
    mkdirSync(dirname(full), { recursive: true })
    writeFileSync(full, content)
    report.completed.push(`${entry.module}:${entry.path}`)
  } catch (e) {
    report.failures.push(`${entry.module}:${entry.path} ${String(e.message || e).slice(0, 160)}`)
  }
}
console.log(JSON.stringify(report, null, 2))
process.exit(report.failures.length ? 1 : 0)