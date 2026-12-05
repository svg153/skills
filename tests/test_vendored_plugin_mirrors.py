"""Vendored upstream mirrors under plugins/ must not enter generated marketplaces.

A plugins/ subdirectory carrying UPSTREAM.md (provenance) but no
distribution.config.json is skipped by generate-distribution.py. Any other
subdirectory without a distribution.config.json still fails validation.
"""

from __future__ import annotations

import importlib.util
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

spec = importlib.util.spec_from_file_location(
    "generate_distribution_vendored", SCRIPTS / "generate-distribution.py"
)
generate_distribution = importlib.util.module_from_spec(spec)
assert spec.loader is not None
spec.loader.exec_module(generate_distribution)


class VendoredPluginMirrorDiscoveryTest(unittest.TestCase):
    def setUp(self) -> None:
        self._original_plugins = generate_distribution.PLUGINS
        self._original_root = generate_distribution.ROOT
        self.tmp = tempfile.TemporaryDirectory()
        generate_distribution.ROOT = Path(self.tmp.name)
        generate_distribution.PLUGINS = generate_distribution.ROOT / "plugins"
        generate_distribution.PLUGINS.mkdir()

    def tearDown(self) -> None:
        generate_distribution.PLUGINS = self._original_plugins
        generate_distribution.ROOT = self._original_root
        self.tmp.cleanup()

    def test_vendored_mirror_without_config_is_skipped(self) -> None:
        mirror = generate_distribution.PLUGINS / "vendored-skill"
        (mirror / "plugins").mkdir(parents=True)
        (mirror / "UPSTREAM.md").write_text("# provenance\n", encoding="utf-8")
        (mirror / "UPSTREAM_VERSION").write_text("1.2.0\n", encoding="utf-8")

        entries = generate_distribution.discover_capability_plugins("root-bundle")

        self.assertEqual(entries, [])

    def test_unregistered_directory_without_provenance_still_fails(self) -> None:
        (generate_distribution.PLUGINS / "half-built").mkdir()

        with self.assertRaises(SystemExit):
            generate_distribution.discover_capability_plugins("root-bundle")


if __name__ == "__main__":
    unittest.main()