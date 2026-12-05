"""Unit tests for scripts/validate-apm-manifests.py."""

from __future__ import annotations

import importlib.util
import shutil
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

SCRIPT_PATH = Path(__file__).resolve().parent.parent / "scripts" / "validate-apm-manifests.py"
_spec = importlib.util.spec_from_file_location("validate_apm_manifests", SCRIPT_PATH)
mod = importlib.util.module_from_spec(_spec); _spec.loader.exec_module(mod)


class TestValidateApmanifests(unittest.TestCase):
    def test_real_repo_conforms(self) -> None:
        """The committed catalog must pass the validator."""
        errors = mod.validate_repo(mod.ROOT)
        self.assertEqual(errors, [])

    def test_canonical_form_enforced(self) -> None:
        """A hand-edited file with quoted version fails canonical check."""
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._create_repo(root, "drifted")
            # Write a drifted file (quoted version)
            skill_dir = root / "skills" / "drifted"
            (skill_dir / "apm.yml").write_text(
                'name: drifted\nversion: "1.0.0"\ndescription: A drift test\nauthor: test\nlicense: MIT\nincludes: auto\ndependencies:\n  apm: []\n  mcp: []\nscripts: {}\n',
                encoding="utf-8",
            )
            errors = mod.validate_repo(root)
            self.assertTrue(
                any("canonical generator form" in e for e in errors),
                f"expected canonical drift error but got: {errors}",
            )

    def test_missing_key_fails(self) -> None:
        """An apm.yml missing a required key is rejected."""
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._create_repo(root, "noauthor")
            skill_dir = root / "skills" / "noauthor"
            (skill_dir / "apm.yml").write_text(
                'name: noauthor\nversion: 1.0.0\ndescription: Missing author test\nlicense: MIT\nincludes: auto\ndependencies:\n  apm: []\n  mcp: []\nscripts: {}\n',
                encoding="utf-8",
            )
            # Also need a SKILL.md with metadata.version for the version check to pass, but we're testing missing key:
            (skill_dir / "SKILL.md").write_text(
                "---\nname: noauthor\ndescription: Test\nlicense: MIT\nmetadata:\n  version: 1.0.0\n---\n# No Author",
                encoding="utf-8",
            )
            errors = mod.validate_repo(root)
            self.assertTrue(any("missing keys" in e or "unexpected keys" in e for e in errors))

    def test_version_mismatch_fails(self) -> None:
        """apm.yml version that differs from SKILL.md metadata version is rejected."""
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._create_repo(root, "vermis")
            skill_dir = root / "skills" / "vermis"
            (skill_dir / "apm.yml").write_text(
                'name: vermis\nversion: 2.0.0\ndescription: Version mismatch test\nauthor: test\nlicense: MIT\nincludes: auto\ndependencies:\n  apm: []\n  mcp: []\nscripts: {}\n',
                encoding="utf-8",
            )
            (skill_dir / "SKILL.md").write_text(
                "---\nname: vermis\ndescription: Test\nlicense: MIT\nmetadata:\n  version: 1.0.0\n---\n# Version test",
                encoding="utf-8",
            )
            errors = mod.validate_repo(root)
            self.assertTrue(
                any("does not match SKILL.md metadata version" in e for e in errors),
                f"expected version mismatch error but got: {errors}",
            )

    def test_external_lock_mismatch_fails(self) -> None:
        """An external manifest with a non-lock commit is rejected."""
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._create_repo(root)
            ext_dir = root / "dependencies" / "external-skills"
            ext_dir.mkdir(parents=True, exist_ok=True)
            ext_dir.joinpath("apm-policy.yml").write_text(
                "name: test-policy\nversion: '1.0.0'\nenforcement: block\ndependencies:\n  allow:\n    - example/fake-repo\n",
                encoding="utf-8",
            )
            ext_dir.joinpath("apm.lock.yaml").write_text(
                "lockfile_version: '1'\napm_version: 0.33.0\ndependencies:\n  - repo_url: example/fake-repo\n    resolved_commit: abcdef0123456789abcdef0123456789abcdef01\n",
                encoding="utf-8",
            )
            ext_dir.joinpath("apm.yml").write_text(
                'name: svg153-external-skills\nversion: 1.0.0\ndescription: Locked external dependencies\nauthor: test\ndependencies:\n  apm:\n  - example/fake-repo#0000000000000000000000000000000000000000\n  mcp: []\nscripts: {}\n',
                encoding="utf-8",
            )
            errors = mod.validate_repo(root)
            self.assertTrue(
                any("not resolved in apm.lock.yaml" in e for e in errors),
                f"expected lock mismatch error but got: {errors}",
            )

    def _create_repo(self, root: Path, *skill_names: str) -> None:
        """Create a minimal repo fixture that the validator can process."""
        (root / "skills").mkdir(exist_ok=True)
        for name in skill_names:
            (root / "skills" / name).mkdir(parents=True, exist_ok=True)
        (root / "dependencies" / "external-skills").mkdir(parents=True, exist_ok=True)

    def test_invalid_version_format_fails(self) -> None:
        """A version that is not a dotted triple is rejected."""
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._create_repo(root, "badver")
            skill_dir = root / "skills" / "badver"
            (skill_dir / "apm.yml").write_text(
                "name: badver\nversion: 1.0\nauthor: test\ndescription: Bad version\ndependencies:\n  apm: []\n  mcp: []\nscripts: {}\n",
                encoding="utf-8",
            )
            (skill_dir / "SKILL.md").write_text(
                "---\nname: badver\ndescription: Test\nlicense: MIT\nmetadata:\n  version: 1.0\n---\n# Bad version",
                encoding="utf-8",
            )
            errors = mod.validate_repo(root)
            self.assertTrue(any("dotted triple string" in e for e in errors))


if __name__ == "__main__":  # pragma: no cover
    unittest.main()