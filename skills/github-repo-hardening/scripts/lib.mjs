// Pure helpers for github-repo-hardening: plan building, authorization hashing,
// classification and template rendering. No fs/gh here so tests stay hermetic.
import { createHash } from 'node:crypto'

export const MODULES = [
  { id: 'ci', paths: ['.github/workflows/ci.yml'] },
  { id: 'release', paths: ['.github/workflows/release.yml'] },
  { id: 'codeql', paths: ['.github/workflows/codeql.yml'] },
  { id: 'dependabot', paths: ['.github/dependabot.yml'] },
  { id: 'templates', paths: ['.github/PULL_REQUEST_TEMPLATE.md', '.github/ISSUE_TEMPLATE/bug_report.yml', '.github/ISSUE_TEMPLATE/feature_request.yml'] },
  { id: 'meta', paths: ['CODEOWNERS', '.editorconfig', '.gitattributes'] },
  { id: 'changelog', paths: ['CHANGELOG.md'] },
  { id: 'badges', paths: ['README.md'], detect: 'badge' },
  { id: 'protection', paths: ['branch-protection'], api: true },
  { id: 'media', paths: ['README.md'], detect: 'media', optional: true },
]

export function sha256Hex(input) {
  return createHash('sha256').update(input).digest('hex')
}

export function renderTemplate(text, vars) {
  return text.replace(/\{\{([a-z_]+)\}\}/g, (m, key) => (key in vars ? vars[key] : m))
}

export function classify(exists, contentMatchesManaged) {
  if (!exists) return 'missing'
  return contentMatchesManaged ? 'matches' : 'differs'
}

// Never emits a delete operation; removal is a human decision outside this skill.
export function planOperation(classification, managed) {
  if (!managed) return 'skip'
  if (classification === 'missing') return 'create'
  if (classification === 'matches') return 'skip'
  return 'replace'
}

export function buildPlan(config, discovery) {
  const entries = discovery.map((d) => {
    const classification = classify(d.exists, d.contentMatchesManaged)
    return {
      module: d.module,
      path: d.path,
      classification,
      operation: planOperation(classification, d.managed),
      api: Boolean(d.api),
    }
  })
  const normalized = JSON.stringify({ repo: config.repo, owner: config.owner, entries })
  return {
    repo: config.repo,
    owner: config.owner,
    entries,
    authorization: { value: sha256Hex(normalized), algorithm: 'sha256' },
  }
}

export function verifyAuthorization(plan, value) {
  if (!value || typeof value !== 'string') return false
  return value === plan.authorization.value
}