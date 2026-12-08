from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from eval_contract import declared_contract


class ContractTests(unittest.TestCase):
    def test_all_catalog_suites_have_declared_grader_identities(self):
        specs = list((ROOT / "evals").glob("*/eval.yaml"))
        self.assertTrue(specs)
        for spec in specs:
            with self.subTest(suite=spec.parent.name):
                contract = declared_contract(spec)
                self.assertGreaterEqual(len(contract["tasks"]), 2)
                self.assertTrue(all(contract["tasks"].values()))

    def test_duplicate_grader_name_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "tasks").mkdir()
            (root / "eval.yaml").write_text("config: {}\ntasks: ['tasks/*.yaml']\n")
            (root / "tasks/a.yaml").write_text("id: a\ngraders:\n- {name: x, type: text}\n- {name: x, type: prompt}\n")
            with self.assertRaises(ValueError):
                declared_contract(root / "eval.yaml")


if __name__ == "__main__":
    unittest.main()
