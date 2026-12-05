#!/usr/bin/env python3
"""Generate cross-agent distribution manifests from canonical catalog state."""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

import yaml

from agent_plugin_mcp import (
    MCPConfigError,
    PLUGIN_SCHEMA,
    mcp_manifest_from_distribution_config,
    normalize_mcp_servers,
)

ROOT = Path(__file__).resolve().parents[1]
SKILLS = ROOT / "skills"
PLUGINS = ROOT / "plugins"
CONFIG_PATH = ROOT / "distribution.config.json"
NAME_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
SEMVER_RE = re.compile(r"^\d+\.\d+\.\d+(?:-[0-9A-Za-z.-]+)?$")

REQUIRED_GENERATED_PATHS = (
    Path("plugin.json"),
    Path("marketplace.json"),
    Path(".agents/plugins/marketplace.json"),
    Path(".codex-plugin/plugin.json"),
    Path(".claude-plugin/plugin.json"),
    Path(".claude-plugin/marketplace.json"),
    Path(".cursor-plugin/marketplace.json"),
    Path("gemini-extension.json"),
)
OPTIONAL_GENERATED_PATHS = (Path("mcp.json"),)
MANAGED_PATHS = REQUIRED_GENERATED_PATHS + OPTIONAL_GENERATED_PATHS


def fail(message: str) -> "NoReturn":
    print(f"ERROR: {message}", file=sys.stderr)
    raise SystemExit(1)


def read_yaml(path: Path) -> dict:
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError) as exc:
        fail(f"{path.relative_to(ROOT)}: cannot read YAML: {exc}")
    if not isinstance(data, dict):
        fail(f"{path.relative_to(ROOT)}: expected a YAML mapping")
    return data


def read_json(path: Path) -> dict:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        fail(f"{path.relative_to(ROOT)}: invalid JSON: {exc}")
    if not isinstance(data, dict):
        fail(f"{path.relative_to(ROOT)}: expected a JSON object")
    return data


def read_frontmatter(path: Path) -> dict:
    text = path.read_text(encoding="utf-8")
    if not text.startswith("---\n"):
        fail(f"{path.relative_to(ROOT)}: missing opening YAML frontmatter delimiter")
    parts = text.split("---\n", 2)
    if len(parts) < 3:
        fail(f"{path.relative_to(ROOT)}: missing closing YAML frontmatter delimiter")
    try:
        data = yaml.safe_load(parts[1])
    except yaml.YAMLError as exc:
        fail(f"{path.relative_to(ROOT)}: invalid YAML frontmatter: {exc}")
    if not isinstance(data, dict):
        fail(f"{path.relative_to(ROOT)}: frontmatter must be a YAML mapping")
    return data


def load_config() -> dict:
    config = read_json(CONFIG_PATH)
    required = (
        "schemaVersion",
        "name",
        "displayName",
        "version",
        "description",
        "author",
        "repository",
        "homepage",
        "category",
    )
    missing = [key for key in required if key not in config]
    if missing:
        fail(f"{CONFIG_PATH.relative_to(ROOT)}: missing keys: {', '.join(missing)}")
    if config["schemaVersion"] != 1:
        fail(f"{CONFIG_PATH.relative_to(ROOT)}: unsupported schemaVersion")
    if not NAME_RE.fullmatch(config["name"]):
        fail(f"{CONFIG_PATH.relative_to(ROOT)}: name must be lowercase kebab-case")
    author = config["author"]
    if not isinstance(author, dict) or not author.get("name") or not author.get("url"):
        fail(f"{CONFIG_PATH.relative_to(ROOT)}: author requires name and url")
    try:
        normalize_mcp_servers(config.get("mcpServers"))
    except MCPConfigError as exc:
        fail(f"{CONFIG_PATH.relative_to(ROOT)}: {exc}")
    return config


def reject_symlink(path: Path) -> None:
    if path.is_symlink():
        fail(f"{path.relative_to(ROOT)}: symlinks are not allowed in canonical skill registration")


def discover_skills() -> tuple[list[str], list[str]]:
    if not SKILLS.is_dir():
        fail("skills/: canonical skill directory is missing")

    catalog_names: list[str] = []
    runtime_names: list[str] = []
    seen_catalog: dict[str, Path] = {}
    seen_runtime: dict[str, Path] = {}

    for skill_dir in sorted(SKILLS.iterdir(), key=lambda path: path.name.casefold()):
        if not skill_dir.is_dir():
            continue
        reject_symlink(skill_dir)

        skill_file = skill_dir / "SKILL.md"
        metadata_file = skill_dir / "metadata.yaml"
        reject_symlink(skill_file)
        reject_symlink(metadata_file)

        if not skill_file.is_file():
            fail(f"{skill_dir.relative_to(ROOT)}: missing SKILL.md")
        if not metadata_file.is_file():
            fail(f"{skill_dir.relative_to(ROOT)}: missing metadata.yaml")

        frontmatter = read_frontmatter(skill_file)
        metadata = read_yaml(metadata_file)
        runtime_name = frontmatter.get("name")
        metadata_name = metadata.get("name")

        if not isinstance(runtime_name, str) or not NAME_RE.fullmatch(runtime_name):
            fail(f"{skill_file.relative_to(ROOT)}: invalid runtime skill name {runtime_name!r}")
        if metadata_name != skill_dir.name:
            fail(
                f"{metadata_file.relative_to(ROOT)}: metadata name {metadata_name!r} "
                f"must match catalog directory {skill_dir.name!r}"
            )
        if not NAME_RE.fullmatch(skill_dir.name):
            fail(f"{skill_dir.relative_to(ROOT)}: invalid catalog directory name")

        catalog_identity = skill_dir.name.casefold()
        previous_catalog = seen_catalog.get(catalog_identity)
        if previous_catalog is not None:
            fail(
                f"case-insensitive catalog collision: {previous_catalog.relative_to(ROOT)} "
                f"and {skill_dir.relative_to(ROOT)}"
            )
        seen_catalog[catalog_identity] = skill_dir

        runtime_identity = runtime_name.casefold()
        previous_runtime = seen_runtime.get(runtime_identity)
        if previous_runtime is not None:
            fail(
                f"case-insensitive runtime collision: {previous_runtime.relative_to(ROOT)} "
                f"and {skill_file.relative_to(ROOT)}"
            )
        seen_runtime[runtime_identity] = skill_file

        catalog_names.append(skill_dir.name)
        runtime_names.append(runtime_name)

    if not catalog_names:
        fail("skills/: no skills discovered")
    return catalog_names, runtime_names


def discover_capability_plugins(root_bundle: str) -> list[dict[str, str]]:
    """Discover independently installable capability packages for generated marketplaces."""
    if not PLUGINS.exists():
        return []
    if not PLUGINS.is_dir() or PLUGINS.is_symlink():
        fail("plugins/: expected a regular directory")

    entries: list[dict[str, str]] = []
    seen = {root_bundle.casefold()}
    for plugin_dir in sorted(PLUGINS.iterdir(), key=lambda path: path.name.casefold()):
        if not plugin_dir.is_dir():
            continue
        reject_symlink(plugin_dir)
        config_path = plugin_dir / "distribution.config.json"
        manifest_path = plugin_dir / "plugin.json"
        if not config_path.is_file():
            # Vendored upstream mirrors keep their upstream layout (with UPSTREAM.md
            # provenance) and are intentionally absent from the generated marketplaces.
            if (plugin_dir / "UPSTREAM.md").is_file():
                continue
            fail(f"{plugin_dir.relative_to(ROOT)}: missing distribution.config.json")
        if not manifest_path.is_file():
            fail(f"{plugin_dir.relative_to(ROOT)}: missing generated plugin.json")
        reject_symlink(config_path)
        reject_symlink(manifest_path)

        config = read_json(config_path)
        if config.get("schemaVersion") != 1:
            fail(f"{config_path.relative_to(ROOT)}: schemaVersion must be 1")
        name = config.get("name")
        version = config.get("version")
        description = config.get("description")
        category = config.get("category", "Developer Tools")
        if not isinstance(name, str) or not NAME_RE.fullmatch(name):
            fail(f"{config_path.relative_to(ROOT)}: invalid plugin name")
        if plugin_dir.name != name:
            fail(
                f"{config_path.relative_to(ROOT)}: plugin name {name!r} "
                f"must match directory {plugin_dir.name!r}"
            )
        if not isinstance(version, str) or not SEMVER_RE.fullmatch(version):
            fail(f"{config_path.relative_to(ROOT)}: invalid semantic version")
        if not isinstance(description, str) or not description.strip():
            fail(f"{config_path.relative_to(ROOT)}: description is required")
        if not isinstance(category, str) or not category.strip():
            fail(f"{config_path.relative_to(ROOT)}: category must be a non-empty string when present")
        identity = name.casefold()
        if identity in seen:
            fail(f"{config_path.relative_to(ROOT)}: duplicate marketplace plugin name {name!r}")
        seen.add(identity)

        manifest = read_json(manifest_path)
        if manifest.get("name") != name or manifest.get("version") != version:
            fail(f"{manifest_path.relative_to(ROOT)}: identity/version drift from package config")

        entries.append(
            {
                "name": name,
                "source": f"./{plugin_dir.relative_to(ROOT).as_posix()}",
                "description": description,
                "version": version,
                "category": category,
            }
        )
    return entries


def dump(value: object) -> str:
    return json.dumps(value, indent=2, ensure_ascii=False) + "\n"


def render(config: dict, catalog_names: list[str], runtime_names: list[str]) -> dict[Path, str]:
    description = config["description"]
    author = config["author"]
    bundle = config["name"]
    version = config["version"]

    keywords = sorted(
        {
            "agent-skills",
            "ai-agents",
            "cross-agent",
            "github-copilot",
            "codex",
            "claude-code",
            "cursor",
            "gemini-cli",
            *catalog_names,
            *runtime_names,
        }
    )

    portable_plugin = {
        "$schema": PLUGIN_SCHEMA,
        "name": bundle,
        "version": version,
        "description": description,
        "author": author,
        "homepage": config["homepage"],
        "repository": config["repository"],
        "keywords": keywords,
    }

    capability_plugins = discover_capability_plugins(bundle)
    marketplace_plugins = [
        {
            "name": bundle,
            "source": "./",
            "description": description,
            "version": version,
        },
        *[
            {
                "name": entry["name"],
                "source": entry["source"],
                "description": entry["description"],
                "version": entry["version"],
            }
            for entry in capability_plugins
        ],
    ]
    root_marketplace = {
        "name": bundle,
        "owner": author,
        "metadata": {"description": description},
        "plugins": marketplace_plugins,
    }

    codex_marketplace_plugins = [
        {
            "name": bundle,
            "source": {"source": "local", "path": "./"},
            "policy": {
                "installation": "AVAILABLE",
                "authentication": "ON_INSTALL",
            },
            "category": config["category"],
        },
        *[
            {
                "name": entry["name"],
                "source": {"source": "local", "path": entry["source"]},
                "policy": {
                    "installation": "AVAILABLE",
                    "authentication": "ON_INSTALL",
                },
                "category": entry["category"],
            }
            for entry in capability_plugins
        ],
    ]

    host_plugin = {
        "name": bundle,
        "version": version,
        "description": description,
        "author": author,
        "repository": config["repository"],
        "skills": "./skills/",
    }

    outputs = {
        Path("plugin.json"): dump(portable_plugin),
        Path("marketplace.json"): dump(root_marketplace),
        Path(".agents/plugins/marketplace.json"): dump(
            {
                "name": bundle,
                "interface": {"displayName": config["displayName"]},
                "plugins": codex_marketplace_plugins,
            }
        ),
        Path(".codex-plugin/plugin.json"): dump(host_plugin),
        Path(".claude-plugin/plugin.json"): dump(host_plugin),
        # Every host marketplace lists the SAME plugins (root bundle + every capability
        # plugin); tests/test_marketplace_parity.py fails if one of them drifts.
        Path(".claude-plugin/marketplace.json"): dump(
            {
                "name": bundle,
                "description": description,
                "owner": author,
                "plugins": marketplace_plugins,
            }
        ),
        Path(".cursor-plugin/marketplace.json"): dump(
            {
                "name": bundle,
                "owner": {"name": author["name"]},
                "metadata": {"description": description},
                "plugins": [
                    {
                        "name": entry["name"],
                        "source": entry["source"],
                        "description": entry["description"],
                    }
                    for entry in marketplace_plugins
                ],
            }
        ),
        Path("gemini-extension.json"): dump(
            {
                "name": bundle,
                "version": version,
                "description": description,
            }
        ),
    }

    try:
        mcp_manifest = mcp_manifest_from_distribution_config(config)
    except MCPConfigError as exc:
        fail(f"{CONFIG_PATH.relative_to(ROOT)}: {exc}")
    if mcp_manifest is not None:
        outputs[Path("mcp.json")] = dump(mcp_manifest)
    return outputs


def check(outputs: dict[Path, str]) -> int:
    drift: list[str] = []
    for relative, expected in outputs.items():
        target = ROOT / relative
        if not target.is_file():
            drift.append(f"{relative}: missing")
            continue
        expected_bytes = expected.encode("utf-8")
        actual_bytes = target.read_bytes()
        if actual_bytes != expected_bytes:
            if actual_bytes.replace(b"\r\n", b"\n") == expected_bytes:
                drift.append(f"{relative}: line-ending drift (CRLF found, generated output uses LF)")
            else:
                drift.append(f"{relative}: stale")
    for relative in OPTIONAL_GENERATED_PATHS:
        if relative not in outputs and (ROOT / relative).exists():
            drift.append(f"{relative}: stale optional output; no MCP servers are configured")
    if drift:
        for item in drift:
            print(f"DRIFT: {item}", file=sys.stderr)
        print(
            "Run `python scripts/generate-distribution.py` and commit the generated files.",
            file=sys.stderr,
        )
        return 1
    print(f"OK: {len(outputs)} cross-agent manifests match canonical catalog state")
    return 0


def write(outputs: dict[Path, str]) -> int:
    changed = 0
    for relative, content in outputs.items():
        target = ROOT / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        previous = target.read_bytes().decode("utf-8") if target.exists() else None
        if previous == content:
            continue
        target.write_text(content, encoding="utf-8", newline="\n")
        print(f"WROTE: {relative}")
        changed += 1
    for relative in OPTIONAL_GENERATED_PATHS:
        if relative in outputs:
            continue
        target = ROOT / relative
        if target.exists():
            target.unlink()
            print(f"REMOVED: {relative}")
            changed += 1
    print(f"OK: {changed} manifest(s) updated")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--check",
        action="store_true",
        help="report generated-manifest drift without writing files",
    )
    args = parser.parse_args()

    config = load_config()
    catalog_names, runtime_names = discover_skills()
    outputs = render(config, catalog_names, runtime_names)
    unknown = set(outputs) - set(MANAGED_PATHS)
    missing_required = set(REQUIRED_GENERATED_PATHS) - set(outputs)
    if unknown or missing_required:
        details = {
            "unknown": sorted(str(path) for path in unknown),
            "missing_required": sorted(str(path) for path in missing_required),
        }
        fail(f"internal generated-path mismatch: {details}")
    print(f"Catalog skills discovered: {len(catalog_names)}")
    print(f"Capability plugins discovered: {len(discover_capability_plugins(config['name']))}")

    if args.check:
        return check(outputs)
    return write(outputs)


if __name__ == "__main__":
    raise SystemExit(main())
