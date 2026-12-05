#!/usr/bin/env python3
"""Validate apm.yml manifests against the canonical catalog APM pattern.

Guards against silent drift between hand-edited manifests and the canonical
generator (skills/skill-publish/scripts/catalog_skill.py render_apm):

- Skill manifests must equal the generator-canonical YAML form
  (yaml.safe_dump with sort_keys=False) and carry the expected key shape.
- Skill manifest version must match the SKILL.md frontmatter metadata version.
- dependencies/external-skills/apm.yml entries must be pinned to commits that
  exist in apm.lock.yaml and locators must match apm-policy.yml allow entries.
"""

from __future__ import annotations

import re
from pathlib import Path
import sys

import yaml

ROOT = Path(__file__).resolve().parents[1]

VERSION_RE = re.compile(r"^\d+\.\d+\.\d+$")
SHA_RE = re.compile(r"^[0-9a-f]{40}$")

SKILL_KEYS = ["name", "version", "description", "author", "license", "includes", "dependencies", "scripts"]
EXTERNAL_NAME = "svg153-external-skills"
EXTERNAL_KEYS = ["name", "version", "description", "author", "dependencies", "scripts"]


CANONICAL_WIDTH = 4096


def canonical_bytes(data: dict) -> bytes:
    return yaml.safe_dump(data, sort_keys=False, allow_unicode=True, width=CANONICAL_WIDTH).encode("utf-8")


def _load_manifest(path: Path) -> tuple[dict | None, list[str]]:
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        return None, [f"{path}: expected a YAML mapping"]
    return data, []


def _check_shape(rel: str, data: dict, keys: list[str]) -> list[str]:
    errors = []
    missing = [k for k in keys if k not in data]
    extra = [k for k in data if k not in keys]
    if missing:
        errors.append(f"{rel}: missing keys {missing}")
    if extra:
        errors.append(f"{rel}: unexpected keys {extra}")
    version = data.get("version")
    if not isinstance(version, str) or not VERSION_RE.match(version):
        errors.append(f"{rel}: version must be a dotted triple string, got {version!r}")
    for field in ("description", "author"):
        if not isinstance(data.get(field), str) or not data.get(field).strip():
            errors.append(f"{rel}: {field} must be a non-empty string")
    deps = data.get("dependencies")
    if not isinstance(deps, dict) or not isinstance(deps.get("apm"), list) or not isinstance(deps.get("mcp"), list):
        errors.append(f"{rel}: dependencies must map apm and mcp to lists")
    if not isinstance(data.get("scripts"), dict):
        errors.append(f"{rel}: scripts must be a mapping")
    return errors


def _check_canonical_form(rel: str, path: Path, data: dict) -> list[str]:
    raw = path.read_bytes()
    expected = canonical_bytes(data)
    if raw != expected:
        return [f"{rel}: not in canonical generator form (yaml.safe_dump, sort_keys=False); regenerate instead of hand-editing"]
    return []


def _skill_md_version(skill_dir: Path) -> str | None:
    skill_md = skill_dir / "SKILL.md"
    if not skill_md.is_file():
        return None
    lines = skill_md.read_text(encoding="utf-8").splitlines()
    if not lines or lines[0].strip() != "---":
        return None
    in_metadata = False
    for line in lines[1:]:
        stripped = line.strip()
        if stripped == "---":
            break
        if stripped.startswith("metadata:"):
            in_metadata = True
            continue
        if in_metadata:
            if line.startswith((" ", "\t")) and stripped.startswith("version:"):
                return stripped.split(":", 1)[1].strip().strip('"').strip("'")
            if not line.startswith((" ", "\t")):
                in_metadata = False
    return None


def validate_skill_manifest(root: Path, skill_dir: Path) -> list[str]:
    rel = f"skills/{skill_dir.name}/apm.yml"
    path = skill_dir / "apm.yml"
    data, errors = _load_manifest(path)
    if data is None:
        return errors
    errors += _check_shape(rel, data, SKILL_KEYS)
    errors += _check_canonical_form(rel, path, data)
    if data.get("name") != skill_dir.name:
        errors.append(f"{rel}: name must match catalog directory {skill_dir.name!r}")
    if data.get("license") in (None, ""):
        errors.append(f"{rel}: license must be non-empty")
    if data.get("includes") != "auto":
        errors.append(f"{rel}: includes must be 'auto'")
    md_version = _skill_md_version(skill_dir)
    if md_version is not None and md_version != data.get("version"):
        errors.append(f"{rel}: version {data.get('version')!r} does not match SKILL.md metadata version {md_version!r}")
    return errors


def validate_external_manifest(root: Path) -> list[str]:
    external_dir = root / "dependencies" / "external-skills"
    rel = "dependencies/external-skills/apm.yml"
    path = external_dir / "apm.yml"
    if not path.is_file():
        return []
    data, errors = _load_manifest(path)
    if data is None:
        return errors
    errors += _check_shape(rel, data, EXTERNAL_KEYS)
    # External pins carry Renovate "# <sha> # vX.Y.Z" comments that do not
    # survive a YAML round trip, so byte-canonical form is not enforced here;
    # shape, policy allow-list, and lock resolution are checked instead.
    if data.get("name") != EXTERNAL_NAME:
        errors.append(f"{rel}: name must be {EXTERNAL_NAME!r}")

    policy_path = external_dir / "apm-policy.yml"
    lock_path = external_dir / "apm.lock.yaml"
    if not policy_path.is_file():
        errors.append(f"{rel}: missing apm-policy.yml allowlist")
        return errors
    if not lock_path.is_file():
        errors.append(f"{rel}: missing apm.lock.yaml")
        return errors
    policy = yaml.safe_load(policy_path.read_text(encoding="utf-8")) or {}
    lock = yaml.safe_load(lock_path.read_text(encoding="utf-8")) or {}
    allow = list(((policy.get("dependencies") or {}).get("allow")) or [])
    require_pinned = bool((policy.get("dependencies") or {}).get("require_pinned_constraint"))
    locked_commits = {
        str(dep.get("resolved_commit"))
        for dep in (lock.get("dependencies") or [])
        if isinstance(dep, dict) and dep.get("resolved_commit")
    }
    for entry in data.get("dependencies", {}).get("apm", []):
        if not isinstance(entry, str) or not entry.strip():
            errors.append(f"{rel}: dependency entries must be non-empty strings")
            continue
        locator, sep, ref = entry.partition("#")
        if require_pinned and (not sep or not SHA_RE.match(ref)):
            errors.append(f"{rel}: dependency {entry!r} must pin a full commit SHA")
            continue
        if sep and not any(locator == a or locator.startswith(a + "/") for a in allow):
            errors.append(f"{rel}: dependency locator {locator!r} is not in apm-policy.yml allow list")
        if sep and ref not in locked_commits:
            errors.append(f"{rel}: dependency ref {ref!r} is not resolved in apm.lock.yaml")
    return errors


def validate_repo(root: Path) -> list[str]:
    errors: list[str] = []
    skills_dir = root / "skills"
    if skills_dir.is_dir():
        for skill_dir in sorted(p for p in skills_dir.iterdir() if p.is_dir()):
            if (skill_dir / "apm.yml").is_file():
                errors += validate_skill_manifest(root, skill_dir)
    errors += validate_external_manifest(root)
    return errors


def main() -> None:
    errors = validate_repo(ROOT)
    if errors:
        for message in errors:
            print(f"ERROR: {message}", file=sys.stderr)
        raise SystemExit(1)
    count = len([p for p in (ROOT / "skills").glob("*/apm.yml")])
    print(f"OK: {count} skill APM manifests plus external-skills aggregate conform to the canonical pattern")


if __name__ == "__main__":
    main()